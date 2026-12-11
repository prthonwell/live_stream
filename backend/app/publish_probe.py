"""Async publish validation queue: resolution + bitrate via MediaMTX API."""

from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from app.mediamtx import find_rtmp_conn, get_path_probe, try_kick_conn, try_kick_path
from app.store import publish_streams as pub_store
from app.util_time import now_iso

logger = logging.getLogger(__name__)

WORKER_COUNT = 2
RETRY_DELAY_SEC = 5.0
MAX_CONNECT_RETRIES = 5
BITRATE_SAMPLE_SEC = 5.0
READY_SETTLE_SEC = 1.5
BITRATE_LIMIT_RATIO = 1.10
DISCONNECT_POLL_SEC = 4.0

_task_q: queue.PriorityQueue = queue.PriorityQueue()
_inflight: set[str] = set()
_inflight_lock = threading.Lock()
_started = False
_start_lock = threading.Lock()


@dataclass(order=True)
class ProbeTask:
    next_retry_at: float
    publish_stream_id: str = field(compare=False)
    retry_count: int = field(compare=False, default=0)
    mtx_conn_id: str | None = field(compare=False, default=None)


def enqueue(
    publish_stream_id: str,
    *,
    retry_count: int = 0,
    delay_sec: float = RETRY_DELAY_SEC,
    mtx_conn_id: str | None = None,
) -> None:
    pub_id = (publish_stream_id or "").strip()
    if not pub_id:
        return
    task = ProbeTask(
        next_retry_at=time.time() + max(0.0, delay_sec),
        publish_stream_id=pub_id,
        retry_count=max(0, int(retry_count)),
        mtx_conn_id=(mtx_conn_id or "").strip() or None,
    )
    _task_q.put(task)


def start_probe_workers() -> None:
    global _started
    with _start_lock:
        if _started:
            return
        _started = True
        for i in range(WORKER_COUNT):
            threading.Thread(
                target=_worker_loop,
                name=f"publish-probe-{i}",
                daemon=True,
            ).start()
        threading.Thread(
            target=_disconnect_loop,
            name="publish-disconnect-poll",
            daemon=True,
        ).start()
        _requeue_testing()
        logger.info("publish probe workers started (%s)", WORKER_COUNT)


def _requeue_testing() -> None:
    try:
        for item in pub_store.list_by_status("testing"):
            enqueue(
                item["id"],
                retry_count=0,
                delay_sec=1.0,
                mtx_conn_id=item.get("mtxConnId"),
            )
    except Exception:
        logger.exception("requeue testing failed")


def _worker_loop() -> None:
    while True:
        try:
            task: ProbeTask = _task_q.get()
        except Exception:
            time.sleep(0.5)
            continue
        try:
            wait = task.next_retry_at - time.time()
            if wait > 0:
                time.sleep(min(wait, 1.0))
                if time.time() < task.next_retry_at:
                    _task_q.put(task)
                    continue
            _run_task(task)
        except Exception:
            logger.exception("probe task failed id=%s", task.publish_stream_id)
        finally:
            _task_q.task_done()


def _claim(pub_id: str) -> bool:
    with _inflight_lock:
        if pub_id in _inflight:
            return False
        _inflight.add(pub_id)
        return True


def _release(pub_id: str) -> None:
    with _inflight_lock:
        _inflight.discard(pub_id)


def _run_task(task: ProbeTask) -> None:
    pub_id = task.publish_stream_id
    if not _claim(pub_id):
        # Another worker is handling; retry later.
        enqueue(pub_id, retry_count=task.retry_count, delay_sec=2.0, mtx_conn_id=task.mtx_conn_id)
        return
    try:
        item = pub_store.find_by_id(pub_id)
        if not item:
            return
        if item.get("status") != "testing":
            return

        conn_id = (task.mtx_conn_id or item.get("mtxConnId") or "").strip() or None
        path = (item.get("mtxPath") or item.get("streamKey") or "").strip().strip("/")

        conn = find_rtmp_conn(conn_id) if conn_id else None
        if not conn and path:
            # Fallback: find publish conn by path
            from app.mediamtx import list_rtmp_connections

            for c in list_rtmp_connections():
                if (c.get("state") or "").lower() != "publish":
                    continue
                if (c.get("path") or "") == path:
                    conn = c
                    conn_id = str(c.get("id") or "") or None
                    if conn_id:
                        cid = conn_id

                        def _set_conn(it: dict[str, Any], _cid: str = cid) -> None:
                            it["mtxConnId"] = _cid
                            it["updatedAt"] = now_iso()

                        pub_store.update_by_id(pub_id, _set_conn)
                    break

        if not conn or (conn.get("state") or "").lower() != "publish":
            _on_not_connected(task, item)
            return

        path_info = get_path_probe(path) if path else None
        if not path_info or not path_info.get("ready"):
            _on_not_connected(task, item)
            return

        time.sleep(READY_SETTLE_SEC)
        # Re-check still testing / same conn
        item = pub_store.find_by_id(pub_id)
        if not item or item.get("status") != "testing":
            return

        width, height = path_info.get("width"), path_info.get("height")
        # Refresh size after settle
        path_info2 = get_path_probe(path)
        if path_info2:
            width = path_info2.get("width") or width
            height = path_info2.get("height") or height

        ok_res, res_msg = _check_resolution(item.get("resolution") or "1080p60", width, height)
        if not ok_res:
            _reject(pub_id, item, res_msg, conn_id=conn_id, path=path)
            return

        ok_br, br_msg = _check_bitrate(item, conn_id)
        if not ok_br:
            _reject(pub_id, item, br_msg, conn_id=conn_id, path=path)
            return

        def _activate(it: dict[str, Any]) -> None:
            it["status"] = "activated"
            it["info"] = "系统 抽检通过（分辨率与码率）"
            it["mtxConnId"] = conn_id
            it["updatedAt"] = now_iso()

        pub_store.update_by_id(pub_id, _activate)
        logger.info("publish activated id=%s", pub_id)
    finally:
        _release(pub_id)


def _on_not_connected(task: ProbeTask, item: dict[str, Any]) -> None:
    retry = task.retry_count + 1
    pub_id = task.publish_stream_id
    if retry > MAX_CONNECT_RETRIES:
        _reject(
            pub_id,
            item,
            f"系统 {MAX_CONNECT_RETRIES}次未检测到推流连接",
            conn_id=task.mtx_conn_id or item.get("mtxConnId"),
            path=item.get("mtxPath") or item.get("streamKey"),
        )
        return
    enqueue(
        pub_id,
        retry_count=retry,
        delay_sec=RETRY_DELAY_SEC,
        mtx_conn_id=task.mtx_conn_id or item.get("mtxConnId"),
    )


def _check_resolution(
    resolution: str, width: Any, height: Any
) -> tuple[bool, str]:
    expected = pub_store.RESOLUTION_SIZE.get(resolution) or pub_store.RESOLUTION_SIZE["1080p60"]
    ew, eh = expected
    try:
        w = int(width) if width is not None else None
        h = int(height) if height is not None else None
    except (TypeError, ValueError):
        w, h = None, None
    if w is None or h is None:
        return False, f"系统 分辨率不符 实际未知 要求{resolution}({ew}x{eh})"
    if w != ew or h != eh:
        return False, f"系统 分辨率不符 实际{w}x{h} 要求{resolution}({ew}x{eh})"
    return True, ""


def _check_bitrate(item: dict[str, Any], conn_id: str | None) -> tuple[bool, str]:
    if not conn_id:
        return False, "系统 码率检测失败 无连接 id"
    c1 = find_rtmp_conn(conn_id)
    if not c1:
        return False, "系统 码率检测失败 连接已断开"
    b1 = int(c1.get("bytesReceived") or 0)
    time.sleep(BITRATE_SAMPLE_SEC)
    c2 = find_rtmp_conn(conn_id)
    if not c2:
        return False, "系统 码率检测失败 采样中连接断开"
    b2 = int(c2.get("bytesReceived") or 0)
    delta = max(0, b2 - b1)
    kbps = (delta * 8) / BITRATE_SAMPLE_SEC / 1000.0
    limit = int(item.get("bitrateKbps") or 6000)
    ceiling = limit * BITRATE_LIMIT_RATIO
    if kbps > ceiling:
        return (
            False,
            f"系统 码率不符 实测{kbps:.0f}kbps 上限{limit}×110%={ceiling:.0f}",
        )
    return True, ""


def _reject(
    pub_id: str,
    item: dict[str, Any],
    info: str,
    *,
    conn_id: str | None,
    path: str | None,
) -> None:
    def _patch_all(it: dict[str, Any]) -> None:
        it["status"] = "rejected"
        it["info"] = info
        it["mtxConnId"] = None
        it["updatedAt"] = now_iso()

    pub_store.update_by_id(pub_id, _patch_all)
    if not try_kick_conn(conn_id):
        try_kick_path(path)
    logger.info("publish rejected id=%s info=%s", pub_id, info)


def _disconnect_loop() -> None:
    while True:
        time.sleep(DISCONNECT_POLL_SEC)
        try:
            _poll_disconnects()
        except Exception:
            logger.exception("disconnect poll failed")


def _poll_disconnects() -> None:
    for item in pub_store.list_by_status("testing", "activated"):
        conn_id = (item.get("mtxConnId") or "").strip()
        if not conn_id:
            continue
        conn = find_rtmp_conn(conn_id)
        if conn and (conn.get("state") or "").lower() == "publish":
            continue
        # Connection gone → init (not disabled)
        pub_id = item["id"]

        def _to_init(it: dict[str, Any]) -> None:
            if it.get("status") not in ("testing", "activated"):
                return
            it["status"] = "init"
            it["mtxConnId"] = None
            it["info"] = "系统 推流断开"
            it["updatedAt"] = now_iso()

        pub_store.update_by_id(pub_id, _to_init)

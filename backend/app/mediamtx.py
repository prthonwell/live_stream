"""Query MediaMTX control API for published paths."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urljoin

from app.config import get_settings
from app.crypto.play_url import normalize_play_path_prefix
from app.errors import AppError
from app.permissions import ip_in_allowlist, normalize_remote_ip


def _api_request(path: str, *, method: str = "GET") -> dict[str, Any] | list[Any] | None:
    settings = get_settings()
    base = (settings.mediamtx_api_base or "").rstrip("/")
    if not base:
        raise AppError(500, 50000, "未配置 MediaMTX API 地址")

    url = urljoin(base + "/", path.lstrip("/"))
    req = urllib.request.Request(url, method=method, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=settings.mediamtx_api_timeout_sec) as resp:
            raw = resp.read().decode("utf-8")
            if not raw.strip():
                return {}
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise AppError(502, 50000, f"MediaMTX 返回错误: HTTP {e.code}") from e
    except urllib.error.URLError as e:
        raise AppError(502, 50000, f"无法连接 MediaMTX: {e.reason}") from e
    except TimeoutError as e:
        raise AppError(502, 50000, "连接 MediaMTX 超时") from e

    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise AppError(502, 50000, "MediaMTX 响应不是合法 JSON") from e


def _api_get(path: str) -> dict[str, Any] | list[Any] | None:
    return _api_request(path, method="GET")


def _track_size(item: dict[str, Any]) -> tuple[int | None, int | None]:
    for t in item.get("tracks2") or []:
        props = t.get("codecProps") or {}
        if "width" in props and "height" in props:
            return props.get("width"), props.get("height")
    return None, None


def path_to_binding(name: str) -> dict[str, str | None]:
    """Map MediaMTX path name to website stream fields."""
    clean = (name or "").strip().strip("/")
    prefix = normalize_play_path_prefix(f"/{clean}") if clean else ""
    parts = clean.split("/") if clean else []
    settings = get_settings()
    ingest = (settings.default_ingest_url or "").rstrip("/") or None
    stream_key = parts[-1] if parts else None
    return {
        "name": clean,
        "playPathPrefix": prefix or None,
        "ingestUrl": ingest,
        "streamKey": stream_key,
    }


def _rtmp_conns_payload() -> dict[str, Any]:
    payload = _api_get("v3/rtmp/conns/list")
    if payload is None:
        payload = _api_get("v3/rtmpconns/list")
    if isinstance(payload, dict):
        return payload
    return {"itemCount": 0, "pageCount": 0, "items": []}


def list_rtmp_connections() -> list[dict[str, Any]]:
    """All RTMP connections known to MediaMTX (publish / read / idle)."""
    payload = _rtmp_conns_payload()
    out: list[dict[str, Any]] = []
    for item in payload.get("items") or []:
        if not isinstance(item, dict):
            continue
        remote = item.get("remoteAddr") or ""
        out.append(
            {
                "id": item.get("id"),
                "created": item.get("created"),
                "remoteAddr": remote,
                "remoteIp": normalize_remote_ip(remote),
                "state": item.get("state") or "",
                "path": (item.get("path") or "").strip().strip("/"),
                "query": item.get("query") or "",
                "bytesReceived": item.get("bytesReceived") or 0,
                "bytesSent": item.get("bytesSent") or 0,
            }
        )
    out.sort(key=lambda x: (x.get("state") != "publish", x.get("path") or "", x.get("remoteAddr") or ""))
    return out


def kick_rtmp_connection(conn_id: str) -> None:
    """Force-close one RTMP connection via MediaMTX control API."""
    cid = (conn_id or "").strip()
    if not cid:
        raise AppError(400, 40000, "缺少连接 id")

    # Prefer current OpenAPI path; fall back to older alias used by some builds.
    for path in (f"v3/rtmp/conns/kick/{cid}", f"v3/rtmpconns/kick/{cid}"):
        result = _api_request(path, method="POST")
        if result is not None:
            return
    raise AppError(404, 40400, "RTMP 连接不存在或已断开")


def kick_publish_by_path(path_name: str) -> dict[str, Any]:
    """Kick the current RTMP publisher bound to a MediaMTX path."""
    clean = (path_name or "").strip().strip("/")
    if not clean:
        raise AppError(400, 40000, "缺少路径名")

    target = None
    for item in list_rtmp_connections():
        if (item.get("state") or "").lower() != "publish":
            continue
        if (item.get("path") or "") == clean:
            target = item
            break
    if not target or not target.get("id"):
        raise AppError(404, 40400, "该路径当前没有推流连接")

    kick_rtmp_connection(str(target["id"]))
    return {"id": target["id"], "path": clean, "remoteAddr": target.get("remoteAddr")}


def _publisher_ips_by_path() -> dict[str, str]:
    """Map path name -> publisher remote IP (host only)."""
    out: dict[str, str] = {}
    for item in list_rtmp_connections():
        if (item.get("state") or "").lower() != "publish":
            continue
        path = item.get("path") or ""
        host = item.get("remoteIp") or ""
        if path and host:
            out[path] = host
    return out


def list_media_paths(*, publish_ips: list[str] | None = None) -> list[dict[str, Any]]:
    """
    List MediaMTX paths.
    If publish_ips is not None, only keep paths whose current RTMP publisher IP is in the list.
    """
    payload = _api_get("v3/paths/list")
    if not isinstance(payload, dict):
        raise AppError(502, 50000, "MediaMTX 响应不是合法 JSON")

    publisher_ips = _publisher_ips_by_path()
    items = payload.get("items") or []
    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("name") or ""
        if not name:
            continue
        clean = name.strip().strip("/")
        publisher_ip = publisher_ips.get(clean)
        if publish_ips is not None:
            # Only streams currently published from an allowed IP
            if not publisher_ip or not ip_in_allowlist(publisher_ip, publish_ips):
                continue

        binding = path_to_binding(name)
        width, height = _track_size(item)
        out.append(
            {
                **binding,
                "ready": bool(item.get("ready")),
                "online": bool(item.get("online")),
                "available": bool(item.get("available", True)),
                "readyTime": item.get("readyTime"),
                "tracks": item.get("tracks") or [],
                "width": width,
                "height": height,
                "sourceType": (item.get("source") or {}).get("type"),
                "publisherIp": publisher_ip,
            }
        )

    out.sort(key=lambda x: (not x.get("ready"), not x.get("online"), x.get("name") or ""))
    return out


def find_rtmp_conn(conn_id: str) -> dict[str, Any] | None:
    cid = (conn_id or "").strip()
    if not cid:
        return None
    for item in list_rtmp_connections():
        if str(item.get("id") or "") == cid:
            return item
    return None


def get_path_probe(path_name: str) -> dict[str, Any] | None:
    """Return ready/width/height for one MediaMTX path, or None if missing."""
    clean = (path_name or "").strip().strip("/")
    if not clean:
        return None
    # Prefer direct get; fall back to list scan.
    for path in (f"v3/paths/get/{clean}", f"v3/paths/get/{clean.replace('/', '%2F')}"):
        payload = _api_get(path)
        if isinstance(payload, dict) and (payload.get("name") or clean):
            width, height = _track_size(payload)
            return {
                "name": (payload.get("name") or clean).strip().strip("/"),
                "ready": bool(payload.get("ready")),
                "online": bool(payload.get("online")),
                "width": width,
                "height": height,
            }
    try:
        for item in list_media_paths():
            if (item.get("name") or "") == clean:
                return {
                    "name": clean,
                    "ready": bool(item.get("ready")),
                    "online": bool(item.get("online")),
                    "width": item.get("width"),
                    "height": item.get("height"),
                }
    except AppError:
        return None
    return None


def try_kick_conn(conn_id: str | None) -> bool:
    if not (conn_id or "").strip():
        return False
    try:
        kick_rtmp_connection(str(conn_id).strip())
        return True
    except AppError:
        return False


def try_kick_path(path_name: str | None) -> bool:
    if not (path_name or "").strip():
        return False
    try:
        kick_publish_by_path(str(path_name).strip())
        return True
    except AppError:
        return False

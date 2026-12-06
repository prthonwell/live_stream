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


def _api_get(path: str) -> dict[str, Any] | list[Any] | None:
    settings = get_settings()
    base = (settings.mediamtx_api_base or "").rstrip("/")
    if not base:
        raise AppError(500, 50000, "未配置 MediaMTX API 地址")

    url = urljoin(base + "/", path.lstrip("/"))
    req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=settings.mediamtx_api_timeout_sec) as resp:
            raw = resp.read().decode("utf-8")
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

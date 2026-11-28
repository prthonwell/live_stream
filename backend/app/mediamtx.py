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
    # If ingest ends with /live and path is live/xxx, key is xxx; ingest stays as-is.
    # If path has multiple segments and ingest is only host-level, still use last segment as key.
    return {
        "name": clean,
        "playPathPrefix": prefix or None,
        "ingestUrl": ingest,
        "streamKey": stream_key,
    }


def list_media_paths() -> list[dict[str, Any]]:
    settings = get_settings()
    base = (settings.mediamtx_api_base or "").rstrip("/")
    if not base:
        raise AppError(500, 50000, "未配置 MediaMTX API 地址")

    url = urljoin(base + "/", "v3/paths/list")
    req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=settings.mediamtx_api_timeout_sec) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        raise AppError(502, 50000, f"MediaMTX 返回错误: HTTP {e.code}") from e
    except urllib.error.URLError as e:
        raise AppError(502, 50000, f"无法连接 MediaMTX: {e.reason}") from e
    except TimeoutError as e:
        raise AppError(502, 50000, "连接 MediaMTX 超时") from e

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as e:
        raise AppError(502, 50000, "MediaMTX 响应不是合法 JSON") from e

    items = payload.get("items") or []
    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("name") or ""
        if not name:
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
            }
        )

    # Prefer currently publishing paths first
    out.sort(key=lambda x: (not x.get("ready"), not x.get("online"), x.get("name") or ""))
    return out

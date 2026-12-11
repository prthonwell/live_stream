"""推流配置持久化、字段归一化与按 id 更新。"""

from __future__ import annotations

from typing import Any, Callable

from app.config import get_settings
from app.crypto.play_url import normalize_play_path_prefix
from app.store.json_store import JsonStore

_FILE = "publish_streams.json"
_KEY = "publish_streams"

RESOLUTIONS = ("1080p60", "1440p30")
BITRATES_KBPS = (4000, 6000, 8000)
STATUSES = ("init", "testing", "activated", "rejected", "disabled")

# resolution code -> expected (width, height); fps checked loosely / later
RESOLUTION_SIZE = {
    "1080p60": (1920, 1080),
    "1440p30": (2560, 1440),
}


def _store() -> JsonStore:
    return JsonStore(get_settings().data_dir / _FILE, {"version": 1, _KEY: []})


def normalize_item(item: dict[str, Any]) -> dict[str, Any]:
    """Migrate legacy enabled → status and fill 1.1 fields."""
    if "status" not in item or item.get("status") not in STATUSES:
        if "enabled" in item:
            item["status"] = "init" if item.get("enabled", True) else "disabled"
        else:
            item["status"] = "init"
    item.pop("enabled", None)

    sk = (item.get("streamKey") or "").strip()
    if not (item.get("mtxPath") or "").strip():
        item["mtxPath"] = sk
    if "mtxConnId" not in item:
        item["mtxConnId"] = None
    if "info" not in item:
        item["info"] = ""
    try:
        br = int(item.get("bitrateKbps") or 6000)
    except (TypeError, ValueError):
        br = 6000
    if br not in BITRATES_KBPS:
        br = 6000
    item["bitrateKbps"] = br
    if not (item.get("resolution") or "").strip() in RESOLUTION_SIZE:
        item["resolution"] = "1080p60"
    return item


def list_all() -> list[dict[str, Any]]:
    return [normalize_item(dict(i)) for i in (_store().read().get(_KEY) or [])]


def save_all(items: list[dict[str, Any]]) -> None:
    cleaned = [normalize_item(dict(i)) for i in items]
    _store().write({"version": 1, _KEY: cleaned})


def find_by_id(item_id: str) -> dict[str, Any] | None:
    for item in list_all():
        if item.get("id") == item_id:
            return item
    return None


def find_by_publish_key(publish_key: str) -> dict[str, Any] | None:
    key = (publish_key or "").strip()
    if not key:
        return None
    for item in list_all():
        if (item.get("publishKey") or "").strip() == key:
            return item
    return None


def list_by_owner(owner_user_id: str) -> list[dict[str, Any]]:
    return [i for i in list_all() if i.get("ownerUserId") == owner_user_id]


def list_by_status(*statuses: str) -> list[dict[str, Any]]:
    wanted = set(statuses)
    return [i for i in list_all() if i.get("status") in wanted]


def publish_ips_of_owner(owner_user_id: str) -> list[str]:
    ips: list[str] = []
    for item in list_by_owner(owner_user_id):
        ip = (item.get("publishIp") or "").strip()
        if ip and ip not in ips:
            ips.append(ip)
    return ips


def play_path_prefix(item: dict[str, Any] | None) -> str | None:
    """HLS directory: /live/{mtxPath} (fallback streamKey)."""
    if not item:
        return None
    path = (item.get("mtxPath") or item.get("streamKey") or "").strip().strip("/")
    if not path:
        return None
    # If mtxPath already looks like live/foo, keep; else prefix /live/
    if path.startswith("live/"):
        return normalize_play_path_prefix(f"/{path}") or None
    return normalize_play_path_prefix(f"/live/{path}") or None


def mutate_all(mutator: Callable[[list[dict[str, Any]]], None]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []

    def _inner(data: dict[str, Any]) -> None:
        items = [normalize_item(dict(i)) for i in (data.get(_KEY) or [])]
        mutator(items)
        data[_KEY] = [normalize_item(dict(i)) for i in items]
        data["version"] = 1
        result.extend(data[_KEY])

    _store().mutate(_inner)
    return result


def update_by_id(item_id: str, patch: Callable[[dict[str, Any]], None]) -> dict[str, Any] | None:
    found: dict[str, Any] | None = None

    def _mut(items: list[dict[str, Any]]) -> None:
        nonlocal found
        for item in items:
            if item.get("id") == item_id:
                patch(item)
                found = dict(item)
                break

    mutate_all(_mut)
    return found

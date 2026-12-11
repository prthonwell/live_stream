"""直播房间持久化（live_rooms.json）与旧 streams 迁移。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.store.json_store import JsonStore

_FILE = "live_rooms.json"
_KEY = "live_rooms"
_LEGACY_FILE = "streams.json"
_LEGACY_KEY = "streams"


def _data_dir() -> Path:
    return get_settings().data_dir


def _migrate_legacy_if_needed() -> None:
    """One-time: streams.json → live_rooms.json (rooms, not MTX paths)."""
    data_dir = _data_dir()
    new_path = data_dir / _FILE
    old_path = data_dir / _LEGACY_FILE
    if new_path.exists() or not old_path.exists():
        return
    try:
        with old_path.open("r", encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, json.JSONDecodeError):
        return
    rooms = raw.get(_LEGACY_KEY) or raw.get(_KEY) or []
    if not isinstance(rooms, list):
        rooms = []
    payload = {"version": int(raw.get("version") or 1), _KEY: rooms}
    tmp = new_path.with_suffix(new_path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    tmp.replace(new_path)
    try:
        old_path.unlink()
    except OSError:
        pass


_DROP_ROOM_FIELDS = ("ingestUrl", "streamKey", "playPathPrefix")


def _store() -> JsonStore:
    _migrate_legacy_if_needed()
    return JsonStore(_data_dir() / _FILE, {"version": 1, _KEY: []})


def _strip_legacy(room: dict[str, Any]) -> dict[str, Any]:
    for key in _DROP_ROOM_FIELDS:
        room.pop(key, None)
    if "publishStreamId" not in room:
        room["publishStreamId"] = None
    return room


def list_rooms() -> list[dict[str, Any]]:
    data = _store().read()
    rooms = data.get(_KEY)
    if rooms is None and _LEGACY_KEY in data:
        rooms = data.get(_LEGACY_KEY)
    return [_strip_legacy(dict(r)) for r in (rooms or [])]


def save_rooms(rooms: list[dict[str, Any]]) -> None:
    cleaned = [_strip_legacy(dict(r)) for r in rooms]
    _store().write({"version": 1, _KEY: cleaned})


def find_by_id(room_id: str) -> dict[str, Any] | None:
    for room in list_rooms():
        if room.get("id") == room_id:
            return room
    return None


# Backward-compatible aliases used by existing router code during rename.
def list_streams() -> list[dict[str, Any]]:
    return list_rooms()


def save_streams(streams: list[dict[str, Any]]) -> None:
    save_rooms(streams)

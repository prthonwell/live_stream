from __future__ import annotations

from typing import Any

from app.config import get_settings
from app.store.json_store import JsonStore


def _store() -> JsonStore:
    return JsonStore(get_settings().data_dir / "streams.json", {"version": 1, "streams": []})


def list_streams() -> list[dict[str, Any]]:
    return list(_store().read().get("streams", []))


def save_streams(streams: list[dict[str, Any]]) -> None:
    _store().write({"version": 1, "streams": streams})


def find_by_id(stream_id: str) -> dict[str, Any] | None:
    for s in list_streams():
        if s.get("id") == stream_id:
            return s
    return None

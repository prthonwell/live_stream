from __future__ import annotations

from typing import Any

from app.config import get_settings
from app.store.json_store import JsonStore


def _store() -> JsonStore:
    return JsonStore(get_settings().data_dir / "users.json", {"version": 1, "users": []})


def list_users() -> list[dict[str, Any]]:
    return list(_store().read().get("users", []))


def save_users(users: list[dict[str, Any]]) -> None:
    _store().write({"version": 1, "users": users})


def find_by_username(username: str) -> dict[str, Any] | None:
    for u in list_users():
        if u.get("username") == username:
            return u
    return None


def find_by_id(user_id: str) -> dict[str, Any] | None:
    for u in list_users():
        if u.get("id") == user_id:
            return u
    return None


def find_by_publish_key(publish_key: str) -> dict[str, Any] | None:
    key = (publish_key or "").strip()
    if not key:
        return None
    for u in list_users():
        if (u.get("publishKey") or "").strip() == key:
            return u
    return None

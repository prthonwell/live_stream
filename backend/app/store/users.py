"""用户账号持久化（users.json）。"""

from __future__ import annotations

from typing import Any

from app.config import get_settings
from app.store.json_store import JsonStore

_DROP_USER_FIELDS = ("publishIps", "publishKey")


def _store() -> JsonStore:
    return JsonStore(get_settings().data_dir / "users.json", {"version": 1, "users": []})


def _strip_legacy(user: dict[str, Any]) -> dict[str, Any]:
    for key in _DROP_USER_FIELDS:
        user.pop(key, None)
    return user


def list_users() -> list[dict[str, Any]]:
    return [_strip_legacy(dict(u)) for u in _store().read().get("users", [])]


def save_users(users: list[dict[str, Any]]) -> None:
    cleaned = [_strip_legacy(dict(u)) for u in users]
    _store().write({"version": 1, "users": cleaned})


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

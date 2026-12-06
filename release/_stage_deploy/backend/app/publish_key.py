"""Generate unique 32-char publish stream keys."""

from __future__ import annotations

import secrets
from typing import Any

from app.store import users as users_store

PUBLISH_KEY_LEN = 32


def new_publish_key() -> str:
    """Return a unique 32-char hex key."""
    for _ in range(16):
        key = secrets.token_hex(PUBLISH_KEY_LEN // 2)
        if not users_store.find_by_publish_key(key):
            return key
    raise RuntimeError("failed to allocate unique publish key")


def assign_publish_key(user: dict[str, Any]) -> str:
    key = new_publish_key()
    user["publishKey"] = key
    return key

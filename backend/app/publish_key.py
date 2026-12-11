"""Generate unique 32-char publish stream keys."""

from __future__ import annotations

import secrets

from app.store import publish_streams as pub_store

PUBLISH_KEY_LEN = 32


def new_publish_key() -> str:
    """Return a unique 32-char hex key (unique across publish_streams)."""
    for _ in range(16):
        key = secrets.token_hex(PUBLISH_KEY_LEN // 2)
        if pub_store.find_by_publish_key(key):
            continue
        return key
    raise RuntimeError("failed to allocate unique publish key")

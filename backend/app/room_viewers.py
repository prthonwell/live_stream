"""In-memory room presence: stream_id -> user_id -> viewer record (TTL + lazy purge)."""

from __future__ import annotations

import time
from threading import RLock
from typing import Any

from app.avatars import avatar_url

VIEWER_TTL_SEC = 60


class RoomViewerStore:
    def __init__(self, ttl_sec: int = VIEWER_TTL_SEC) -> None:
        self._ttl = ttl_sec
        self._lock = RLock()
        # stream_id -> { user_id -> record }
        self._rooms: dict[str, dict[str, dict[str, Any]]] = {}

    def _purge_room_unlocked(self, stream_id: str, now: float) -> None:
        room = self._rooms.get(stream_id)
        if not room:
            return
        expired = [uid for uid, rec in room.items() if float(rec.get("expiresAt", 0)) <= now]
        for uid in expired:
            del room[uid]
        if not room:
            self._rooms.pop(stream_id, None)

    def touch(self, stream_id: str, user: dict[str, Any]) -> dict[str, Any]:
        """Upsert viewer and extend expiry; lazy-purge this room first."""
        now = time.time()
        expires_at = now + self._ttl
        record = {
            "userId": user["id"],
            "username": user.get("username"),
            "displayName": user.get("displayName"),
            "avatarUrl": avatar_url(user),
            "expiresAt": expires_at,
        }
        with self._lock:
            self._purge_room_unlocked(stream_id, now)
            room = self._rooms.setdefault(stream_id, {})
            room[user["id"]] = record
            return {
                "viewerCount": len(room),
                "expiresAt": expires_at,
                "ttlSec": self._ttl,
            }

    def list_viewers(self, stream_id: str) -> list[dict[str, Any]]:
        now = time.time()
        with self._lock:
            self._purge_room_unlocked(stream_id, now)
            room = self._rooms.get(stream_id) or {}
            out = []
            for rec in room.values():
                out.append(
                    {
                        "userId": rec["userId"],
                        "username": rec.get("username"),
                        "displayName": rec.get("displayName"),
                        "avatarUrl": rec.get("avatarUrl"),
                    }
                )
            return out

    def viewer_count(self, stream_id: str) -> int:
        return len(self.list_viewers(stream_id))

    def clear_stream(self, stream_id: str) -> None:
        with self._lock:
            self._rooms.pop(stream_id, None)


room_viewers = RoomViewerStore()

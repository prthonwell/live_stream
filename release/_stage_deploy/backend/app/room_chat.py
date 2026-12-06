"""In-memory per-room chat ring buffer for short-polling clients."""

from __future__ import annotations

from collections import deque
from threading import RLock
from typing import Any

from app.avatars import avatar_url
from app.util_id import new_id
from app.util_time import now_iso

MAX_MESSAGES_PER_ROOM = 100
MAX_TEXT_LEN = 500


class RoomChatStore:
    def __init__(self, max_messages: int = MAX_MESSAGES_PER_ROOM) -> None:
        self._max = max_messages
        self._lock = RLock()
        self._rooms: dict[str, deque[dict[str, Any]]] = {}

    def append(self, stream_id: str, user: dict[str, Any], text: str) -> dict[str, Any]:
        msg = {
            "id": new_id("msg"),
            "userId": user["id"],
            "username": user.get("username"),
            "displayName": user.get("displayName"),
            "avatarUrl": avatar_url(user),
            "text": text,
            "createdAt": now_iso(),
        }
        with self._lock:
            room = self._rooms.get(stream_id)
            if room is None:
                room = deque(maxlen=self._max)
                self._rooms[stream_id] = room
            room.append(msg)
        return dict(msg)

    def list_after(self, stream_id: str, after_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            room = self._rooms.get(stream_id)
            if not room:
                return []
            messages = list(room)

        if not after_id:
            return messages

        idx = next((i for i, m in enumerate(messages) if m["id"] == after_id), None)
        if idx is None:
            # Cursor gone (rotated out) → return latest window
            return messages
        return messages[idx + 1 :]

    def clear_stream(self, stream_id: str) -> None:
        with self._lock:
            self._rooms.pop(stream_id, None)


room_chat = RoomChatStore()

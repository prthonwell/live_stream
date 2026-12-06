"""In-memory single-login registry (thread-safe map, akin to ConcurrentHashMap)."""

from __future__ import annotations

from threading import RLock


class LoginSessionStore:
    """user_id -> current access-token jti. New login overwrites and kicks the old one."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._by_user: dict[str, str] = {}

    def put(self, user_id: str, jti: str) -> None:
        with self._lock:
            self._by_user[user_id] = jti

    def matches(self, user_id: str, jti: str | None) -> bool:
        if not jti:
            return False
        with self._lock:
            return self._by_user.get(user_id) == jti

    def remove(self, user_id: str, jti: str | None = None) -> None:
        with self._lock:
            current = self._by_user.get(user_id)
            if current is None:
                return
            if jti is None or current == jti:
                del self._by_user[user_id]


login_sessions = LoginSessionStore()

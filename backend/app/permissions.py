"""Publish / stream-management helpers."""

from __future__ import annotations

from typing import Any


def user_can_publish(user: dict[str, Any]) -> bool:
    if user.get("role") == "admin":
        return True
    return bool(user.get("canPublish"))


def normalize_remote_ip(remote_addr: str | None) -> str | None:
    if not remote_addr:
        return None
    addr = remote_addr.strip()
    if addr.startswith("["):
        end = addr.find("]")
        if end > 1:
            return addr[1:end]
    if addr.count(":") == 1:
        return addr.split(":", 1)[0]
    return addr


def ip_in_allowlist(remote_addr: str | None, allowlist: list[str]) -> bool:
    if not allowlist:
        return False
    host = normalize_remote_ip(remote_addr)
    if not host:
        return False
    allowed = {a.strip() for a in allowlist if a and a.strip()}
    return host in allowed or (remote_addr or "") in allowed


def can_manage_stream(stream: dict[str, Any], user: dict[str, Any]) -> bool:
    if user.get("role") == "admin":
        return True
    if not user_can_publish(user):
        return False
    return stream.get("creatorUserId") == user.get("id")

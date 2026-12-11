"""JWT：登录 access token 与 play session token。"""

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import jwt

from app.config import get_settings


def _encode(payload: dict[str, Any], ttl_sec: int) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    body = {
        **payload,
        "iat": now,
        "exp": now + timedelta(seconds=ttl_sec),
    }
    return jwt.encode(body, settings.jwt_secret, algorithm="HS256")


def create_access_token(*, user_id: str, username: str, role: str) -> tuple[str, str]:
    """Return (jwt, jti). Caller must register jti in the single-login session map."""
    settings = get_settings()
    jti = uuid4().hex
    token = _encode(
        {"sub": user_id, "username": username, "role": role, "type": "access", "jti": jti},
        settings.access_token_ttl_sec,
    )
    return token, jti


def create_play_session_token(*, user_id: str, stream_id: str) -> str:
    settings = get_settings()
    return _encode(
        {"sub": user_id, "streamId": stream_id, "type": "play_session"},
        settings.play_session_ttl_sec,
    )


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    settings = get_settings()
    payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("unexpected token type")
    return payload

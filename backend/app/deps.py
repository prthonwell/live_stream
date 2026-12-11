"""FastAPI 依赖：解析当前用户、管理员与可推流校验。"""

from typing import Any

import jwt
from fastapi import Depends, Header

from app.crypto.tokens import decode_token
from app.errors import AppError
from app.permissions import user_can_publish
from app.sessions import login_sessions
from app.store import users as users_store


def get_current_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(401, 40100, "未登录或令牌无效")
    token = authorization[7:].strip()
    try:
        payload = decode_token(token, "access")
    except jwt.PyJWTError:
        raise AppError(401, 40100, "未登录或令牌无效") from None
    user_id = payload.get("sub", "")
    jti = payload.get("jti")
    if not login_sessions.matches(user_id, jti):
        raise AppError(401, 40102, "账号已在其他设备登录")
    user = users_store.find_by_id(user_id)
    if not user or not user.get("enabled", False):
        raise AppError(401, 40100, "未登录或令牌无效")
    # Attach session id for logout without re-decoding the header.
    out = dict(user)
    out["_jti"] = jti
    return out


def require_admin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user.get("role") != "admin":
        raise AppError(403, 40300, "无权限")
    return user


def require_publisher(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if not user_can_publish(user):
        raise AppError(403, 40300, "无推流权限")
    return user

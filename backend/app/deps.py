from typing import Any

import jwt
from fastapi import Depends, Header

from app.crypto.tokens import decode_token
from app.errors import AppError
from app.store import users as users_store


def get_current_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(401, 40100, "未登录或令牌无效")
    token = authorization[7:].strip()
    try:
        payload = decode_token(token, "access")
    except jwt.PyJWTError:
        raise AppError(401, 40100, "未登录或令牌无效") from None
    user = users_store.find_by_id(payload.get("sub", ""))
    if not user or not user.get("enabled", False):
        raise AppError(401, 40100, "未登录或令牌无效")
    return user


def require_admin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user.get("role") != "admin":
        raise AppError(403, 40300, "无权限")
    return user

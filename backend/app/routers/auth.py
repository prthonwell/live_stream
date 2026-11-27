from fastapi import APIRouter, Depends

from app.config import get_settings
from app.crypto.passwords import verify_password
from app.crypto.tokens import create_access_token
from app.deps import get_current_user
from app.errors import AppError, ok
from app.schemas import LoginRequest
from app.store import users as users_store

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _brief(user: dict):
    return {
        "id": user["id"],
        "username": user["username"],
        "displayName": user.get("displayName"),
        "role": user["role"],
    }


@router.post("/login")
def login(body: LoginRequest):
    user = users_store.find_by_username(body.username)
    if not user or not user.get("enabled", False) or not verify_password(body.password, user["passwordHash"]):
        raise AppError(401, 40101, "用户名或密码错误")
    settings = get_settings()
    token = create_access_token(user_id=user["id"], username=user["username"], role=user["role"])
    return ok(
        {
            "accessToken": token,
            "tokenType": "Bearer",
            "expiresIn": settings.access_token_ttl_sec,
            "user": _brief(user),
        }
    )


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return ok(_brief(user))


@router.post("/logout")
def logout(user: dict = Depends(get_current_user)):
    _ = user
    return ok(None)

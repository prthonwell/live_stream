from fastapi import APIRouter, Depends

from app.config import get_settings
from app.crypto.passwords import hash_password, verify_password
from app.crypto.tokens import create_access_token
from app.deps import get_current_user
from app.errors import AppError, ok
from app.schemas import LoginRequest, SelfProfileUpdate
from app.sessions import login_sessions
from app.store import users as users_store
from app.util_time import now_iso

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
    token, jti = create_access_token(user_id=user["id"], username=user["username"], role=user["role"])
    # Overwrite any existing session → previous device is kicked on next request.
    login_sessions.put(user["id"], jti)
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


@router.put("/me")
def update_me(body: SelfProfileUpdate, user: dict = Depends(get_current_user)):
    if body.displayName is None and body.password is None:
        raise AppError(400, 40000, "参数错误")
    if body.password is not None and body.password == "":
        raise AppError(400, 40000, "密码不能为空")

    users = users_store.list_users()
    target = next((u for u in users if u["id"] == user["id"]), None)
    if not target:
        raise AppError(401, 40100, "未登录或令牌无效")

    if body.displayName is not None:
        name = body.displayName.strip()
        target["displayName"] = name or None
    if body.password is not None:
        target["passwordHash"] = hash_password(body.password)
    target["updatedAt"] = now_iso()
    users_store.save_users(users)
    return ok(_brief(target))


@router.post("/logout")
def logout(user: dict = Depends(get_current_user)):
    login_sessions.remove(user["id"], user.get("_jti"))
    return ok(None)

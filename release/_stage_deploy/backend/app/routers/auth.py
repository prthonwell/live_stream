from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.avatars import avatar_url, save_avatar_upload
from app.config import get_settings
from app.crypto.passwords import hash_password, verify_password
from app.crypto.tokens import create_access_token
from app.deps import get_current_user
from app.errors import AppError, ok
from app.permissions import normalize_publish_ips, user_can_publish
from app.publish_key import assign_publish_key
from app.schemas import LoginRequest
from app.sessions import login_sessions
from app.store import users as users_store
from app.util_time import now_iso

router = APIRouter(prefix="/api/auth", tags=["auth"])

_USERNAME_MAX = 32


def _normalize_publish_ip_text(raw: str | None) -> list[str] | None:
    """Parse form text into a single-IP list, or None if field omitted."""
    if raw is None:
        return None
    parts = [p.strip() for p in raw.replace("\n", ",").split(",") if p.strip()]
    try:
        return normalize_publish_ips(parts)
    except ValueError as e:
        raise AppError(400, 40000, str(e)) from e


def _brief(user: dict):
    return {
        "id": user["id"],
        "username": user["username"],
        "displayName": user.get("displayName"),
        "role": user["role"],
        "avatar": user.get("avatar"),
        "avatarUrl": avatar_url(user),
        "canPublish": user_can_publish(user),
        "publishIps": user.get("publishIps") or [],
        "publishKey": user.get("publishKey") or None,
    }


def _normalize_username(raw: str) -> str:
    name = (raw or "").strip()
    if not name or len(name) > _USERNAME_MAX:
        raise AppError(400, 40000, "账号长度不合法")
    if any(ch.isspace() for ch in name):
        raise AppError(400, 40000, "账号不能包含空格")
    return name


@router.post("/login")
def login(body: LoginRequest):
    user = users_store.find_by_username(body.username)
    if not user or not user.get("enabled", False) or not verify_password(body.password, user["passwordHash"]):
        raise AppError(401, 40101, "用户名或密码错误")
    settings = get_settings()
    token, jti = create_access_token(user_id=user["id"], username=user["username"], role=user["role"])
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
async def update_me(
    username: str | None = Form(default=None),
    displayName: str | None = Form(default=None),
    password: str | None = Form(default=None),
    publishIps: str | None = Form(default=None),
    avatar: UploadFile | None = File(default=None),
    user: dict = Depends(get_current_user),
):
    has_avatar = avatar is not None and (avatar.filename or "").strip() != ""
    publish_ips = _normalize_publish_ip_text(publishIps)
    if (
        username is None
        and displayName is None
        and password is None
        and publish_ips is None
        and not has_avatar
    ):
        raise AppError(400, 40000, "参数错误")
    if password is not None and password == "":
        raise AppError(400, 40000, "密码不能为空")

    users = users_store.list_users()
    target = next((u for u in users if u["id"] == user["id"]), None)
    if not target:
        raise AppError(401, 40100, "未登录或令牌无效")

    if username is not None:
        new_name = _normalize_username(username)
        if new_name != target["username"]:
            conflict = users_store.find_by_username(new_name)
            if conflict and conflict["id"] != target["id"]:
                raise AppError(409, 40900, "用户名已存在")
            target["username"] = new_name

    if displayName is not None:
        name = displayName.strip()
        target["displayName"] = name or None

    if password is not None:
        target["passwordHash"] = hash_password(password)

    if publish_ips is not None:
        if not user_can_publish(target):
            raise AppError(403, 40300, "无推流权限，不能配置推流 IP")
        target["publishIps"] = publish_ips

    if has_avatar:
        previous = {"avatar": target.get("avatar")}
        target["avatar"] = await save_avatar_upload(target["id"], avatar, previous=previous)
    elif "avatar" not in target:
        target["avatar"] = None

    target["updatedAt"] = now_iso()
    users_store.save_users(users)
    return ok(_brief(target))


@router.post("/me/publish-key")
def regenerate_my_publish_key(user: dict = Depends(get_current_user)):
    """Generate a new 32-char publish key for the current publisher (cannot set manually)."""
    if not user_can_publish(user):
        raise AppError(403, 40300, "无推流权限")
    users = users_store.list_users()
    target = next((u for u in users if u["id"] == user["id"]), None)
    if not target:
        raise AppError(401, 40100, "未登录或令牌无效")
    assign_publish_key(target)
    target["updatedAt"] = now_iso()
    users_store.save_users(users)
    return ok(_brief(target))


@router.post("/logout")
def logout(user: dict = Depends(get_current_user)):
    login_sessions.remove(user["id"], user.get("_jti"))
    return ok(None)

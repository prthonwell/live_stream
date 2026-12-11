"""管理员用户管理 CRUD。"""

from fastapi import APIRouter, Depends, Query

from app.avatars import avatar_url, delete_avatar_file
from app.crypto.passwords import hash_password
from app.deps import require_admin
from app.errors import AppError, ok
from app.permissions import user_can_publish
from app.schemas import UserCreate, UserUpdate
from app.store import users as users_store
from app.util_id import new_id
from app.util_time import now_iso

router = APIRouter(prefix="/api/users", tags=["users"])

MAX_USERS = 30


def _normalize_allowed_ips(ips: list[str] | None) -> list[str]:
    if not ips:
        return []
    out: list[str] = []
    for item in ips:
        s = str(item).strip()
        if s and s not in out:
            out.append(s)
    return out


def _public(user: dict) -> dict:
    return {
        "id": user["id"],
        "username": user["username"],
        "displayName": user.get("displayName"),
        "role": user["role"],
        "avatar": user.get("avatar"),
        "avatarUrl": avatar_url(user),
        "allowedIps": user.get("allowedIps") or [],
        "canPublish": user_can_publish(user),
        "enabled": user.get("enabled", True),
        "createdAt": user["createdAt"],
        "updatedAt": user["updatedAt"],
    }


@router.get("")
def list_users(q: str | None = Query(default=None), admin: dict = Depends(require_admin)):
    _ = admin
    users = users_store.list_users()
    if q:
        needle = q.lower()
        users = [
            u
            for u in users
            if needle in (u.get("username") or "").lower()
            or needle in (u.get("displayName") or "").lower()
        ]
    return ok([_public(u) for u in users])


@router.post("")
def create_user(body: UserCreate, admin: dict = Depends(require_admin)):
    _ = admin
    if body.role not in ("admin", "user"):
        raise AppError(400, 40000, "参数错误")
    users = users_store.list_users()
    if len(users) >= MAX_USERS:
        raise AppError(400, 40000, f"用户总数不能超过 {MAX_USERS}")
    if users_store.find_by_username(body.username):
        raise AppError(409, 40900, "用户名已存在")
    now = now_iso()
    can_publish = True if body.role == "admin" else bool(body.canPublish)
    user = {
        "id": new_id("usr"),
        "username": body.username,
        "passwordHash": hash_password(body.password),
        "role": body.role,
        "allowedIps": _normalize_allowed_ips(body.allowedIps),
        "displayName": body.displayName,
        "avatar": None,
        "canPublish": can_publish,
        "enabled": body.enabled,
        "createdAt": now,
        "updatedAt": now,
    }
    users.append(user)
    users_store.save_users(users)
    return ok(_public(user))


@router.put("/{user_id}")
def update_user(user_id: str, body: UserUpdate, admin: dict = Depends(require_admin)):
    _ = admin
    users = users_store.list_users()
    target = None
    for u in users:
        if u["id"] == user_id:
            target = u
            break
    if not target:
        raise AppError(404, 40400, "资源不存在")
    if body.password is not None:
        if not body.password:
            raise AppError(400, 40000, "参数错误")
        target["passwordHash"] = hash_password(body.password)
    if body.displayName is not None:
        target["displayName"] = body.displayName
    if body.role is not None:
        if body.role not in ("admin", "user"):
            raise AppError(400, 40000, "参数错误")
        target["role"] = body.role
        if body.role == "admin":
            target["canPublish"] = True
    if body.allowedIps is not None:
        target["allowedIps"] = _normalize_allowed_ips(body.allowedIps)
    if body.canPublish is not None:
        if target.get("role") == "admin":
            target["canPublish"] = True
        else:
            target["canPublish"] = bool(body.canPublish)
    if body.enabled is not None:
        if body.enabled is False and target.get("role") == "admin":
            admin_count = sum(1 for u in users if u.get("role") == "admin" and u.get("enabled", True))
            if admin_count <= 1:
                raise AppError(400, 40000, "不能禁用唯一管理员")
        target["enabled"] = body.enabled
    if "canPublish" not in target:
        target["canPublish"] = target.get("role") == "admin"
    target["updatedAt"] = now_iso()
    users_store.save_users(users)
    return ok(_public(target))


@router.delete("/{user_id}")
def delete_user(user_id: str, admin: dict = Depends(require_admin)):
    users = users_store.list_users()
    target = next((u for u in users if u["id"] == user_id), None)
    if not target:
        raise AppError(404, 40400, "资源不存在")
    if target["id"] == admin["id"]:
        raise AppError(400, 40000, "不能删除当前登录账号")
    if target.get("role") == "admin":
        admin_count = sum(1 for u in users if u.get("role") == "admin")
        if admin_count <= 1:
            raise AppError(400, 40000, "不能删除唯一管理员")
    delete_avatar_file(target)
    users = [u for u in users if u["id"] != user_id]
    users_store.save_users(users)
    return ok(None)

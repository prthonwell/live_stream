from fastapi import APIRouter, Depends, Query

from app.crypto.passwords import hash_password
from app.deps import require_admin
from app.errors import AppError, ok
from app.schemas import UserCreate, UserUpdate
from app.store import users as users_store
from app.util_id import new_id
from app.util_time import now_iso

router = APIRouter(prefix="/api/users", tags=["users"])


def _public(user: dict) -> dict:
    return {
        "id": user["id"],
        "username": user["username"],
        "displayName": user.get("displayName"),
        "role": user["role"],
        "allowedIps": user.get("allowedIps") or [],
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
    if users_store.find_by_username(body.username):
        raise AppError(409, 40900, "用户名已存在")
    now = now_iso()
    user = {
        "id": new_id("usr"),
        "username": body.username,
        "passwordHash": hash_password(body.password),
        "role": body.role,
        "allowedIps": body.allowedIps or [],
        "displayName": body.displayName,
        "enabled": body.enabled,
        "createdAt": now,
        "updatedAt": now,
    }
    users = users_store.list_users()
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
    if body.allowedIps is not None:
        target["allowedIps"] = body.allowedIps
    if body.enabled is not None:
        if body.enabled is False and target.get("role") == "admin":
            admin_count = sum(1 for u in users if u.get("role") == "admin" and u.get("enabled", True))
            if admin_count <= 1:
                raise AppError(400, 40000, "不能禁用唯一管理员")
        target["enabled"] = body.enabled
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
    users = [u for u in users if u["id"] != user_id]
    users_store.save_users(users)
    return ok(None)

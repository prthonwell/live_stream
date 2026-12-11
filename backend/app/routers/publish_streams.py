"""推流表 CRUD、换密钥、停用/启用与元数据枚举。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.config import get_settings
from app.deps import get_current_user
from app.errors import AppError, ok
from app.mediamtx import try_kick_conn, try_kick_path
from app.permissions import user_can_publish
from app.publish_key import new_publish_key
from app.schemas import PublishStreamCreate, PublishStreamUpdate
from app.store import publish_streams as pub_store
from app.store import users as users_store
from app.util_id import new_id
from app.util_time import now_iso

router = APIRouter(prefix="/api/publish-streams", tags=["publish-streams"])

RESOLUTION_LABELS = {
    "1080p60": "1080p 60fps",
    "1440p30": "1440p 30fps",
}

STATUS_LABELS = {
    "init": "未推流",
    "testing": "抽检中",
    "activated": "已激活",
    "rejected": "已拒绝",
    "disabled": "已停用",
}


def _operator_name(user: dict[str, Any]) -> str:
    return (user.get("displayName") or user.get("username") or "用户").strip() or "用户"


def _obs_stream_key(item: dict[str, Any]) -> str | None:
    name = (item.get("streamKey") or "").strip()
    key = (item.get("publishKey") or "").strip()
    if not name or not key:
        return None
    return f"{name}?pass={key}"


def _is_owner(item: dict[str, Any], user: dict[str, Any]) -> bool:
    return item.get("ownerUserId") == user.get("id")


def _public(item: dict[str, Any], user: dict[str, Any] | None = None) -> dict[str, Any]:
    res = item.get("resolution") or "1080p60"
    status = item.get("status") or "init"
    show_secret = False
    if user is not None:
        show_secret = user.get("role") == "admin" or _is_owner(item, user)
    out = {
        "id": item["id"],
        "name": item.get("name") or "",
        "publishIp": item.get("publishIp") or "",
        "streamKey": item.get("streamKey") or "",
        "mtxPath": item.get("mtxPath") or item.get("streamKey") or "",
        "mtxConnId": item.get("mtxConnId"),
        "resolution": res,
        "resolutionLabel": RESOLUTION_LABELS.get(res, res),
        "bitrateKbps": int(item.get("bitrateKbps") or 6000),
        "ingestUrl": item.get("ingestUrl") or "",
        "ownerUserId": item.get("ownerUserId"),
        "ownerName": item.get("ownerName") or "",
        "status": status,
        "statusLabel": STATUS_LABELS.get(status, status),
        "info": item.get("info") or "",
        "createdAt": item.get("createdAt"),
        "updatedAt": item.get("updatedAt"),
    }
    if show_secret:
        out["publishKey"] = item.get("publishKey") or ""
        out["obsStreamKey"] = _obs_stream_key(item)
    else:
        out["publishKey"] = None
        out["obsStreamKey"] = None
    return out


def _can_manage(item: dict[str, Any], user: dict[str, Any]) -> bool:
    if user.get("role") == "admin":
        return True
    if not user_can_publish(user):
        return False
    return _is_owner(item, user)


def _require_manage(item: dict[str, Any], user: dict[str, Any]) -> None:
    if not _can_manage(item, user):
        raise AppError(403, 40300, "无权限")


def _require_can_create(user: dict[str, Any]) -> None:
    if user.get("role") == "admin" or user_can_publish(user):
        return
    raise AppError(403, 40300, "当前账号不允许创建推流")


def _validate_resolution(value: str | None) -> str:
    res = (value or "1080p60").strip()
    if res not in pub_store.RESOLUTIONS:
        raise AppError(400, 40000, "分辨率仅支持 1080p60 / 1440p30")
    return res


def _validate_bitrate(value: int | None) -> int:
    try:
        br = int(value if value is not None else 6000)
    except (TypeError, ValueError) as e:
        raise AppError(400, 40000, "码率仅支持 4000 / 6000 / 8000") from e
    if br not in pub_store.BITRATES_KBPS:
        raise AppError(400, 40000, "码率仅支持 4000 / 6000 / 8000")
    return br


def _owner_fields(owner: dict[str, Any]) -> tuple[str, str]:
    return owner["id"], (owner.get("displayName") or owner.get("username") or "")


@router.get("")
def list_publish_streams(
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    user: dict = Depends(get_current_user),
):
    if user.get("role") == "admin":
        items = pub_store.list_all()
    elif user_can_publish(user):
        items = pub_store.list_by_owner(user["id"])
    else:
        items = []

    if status:
        st = status.strip()
        items = [i for i in items if (i.get("status") or "") == st]

    if q:
        needle = q.lower()
        items = [
            i
            for i in items
            if needle in (i.get("name") or "").lower()
            or needle in (i.get("streamKey") or "").lower()
            or needle in (i.get("ownerName") or "").lower()
            or needle in (i.get("publishIp") or "").lower()
            or needle in (i.get("mtxPath") or "").lower()
        ]
    return ok([_public(i, user) for i in items])


@router.get("/meta/resolutions")
def list_resolutions(user: dict = Depends(get_current_user)):
    _ = user
    return ok([{"value": k, "label": RESOLUTION_LABELS[k]} for k in pub_store.RESOLUTIONS])


@router.get("/meta/bitrates")
def list_bitrates(user: dict = Depends(get_current_user)):
    _ = user
    return ok([{"value": b, "label": f"{b} kbps"} for b in pub_store.BITRATES_KBPS])


@router.get("/meta/statuses")
def list_statuses(user: dict = Depends(get_current_user)):
    _ = user
    return ok([{"value": s, "label": STATUS_LABELS[s]} for s in pub_store.STATUSES])


@router.post("")
def create_publish_stream(body: PublishStreamCreate, user: dict = Depends(get_current_user)):
    _require_can_create(user)

    owner = user
    if user.get("role") == "admin" and body.ownerUserId:
        owner = users_store.find_by_id(body.ownerUserId)
        if not owner:
            raise AppError(404, 40400, "所属人不存在")
        if not user_can_publish(owner) and owner.get("role") != "admin":
            raise AppError(400, 40000, "所属人没有推流权限")

    settings = get_settings()
    now = now_iso()
    owner_id, owner_name = _owner_fields(owner)
    stream_key = (body.streamKey or "").strip()
    item = {
        "id": new_id("pub"),
        "name": (body.name or "").strip() or "未命名推流",
        "publishIp": (body.publishIp or "").strip(),
        "streamKey": stream_key,
        "mtxPath": stream_key,
        "mtxConnId": None,
        "publishKey": new_publish_key(),
        "resolution": _validate_resolution(body.resolution),
        "bitrateKbps": _validate_bitrate(body.bitrateKbps),
        "ingestUrl": (body.ingestUrl or "").strip() or settings.default_ingest_url,
        "ownerUserId": owner_id,
        "ownerName": owner_name,
        "status": "init",
        "info": "",
        "createdAt": now,
        "updatedAt": now,
    }
    if not item["publishIp"]:
        raise AppError(400, 40000, "请填写推流 IP")
    if not item["streamKey"]:
        raise AppError(400, 40000, "请填写 streamKey")

    items = pub_store.list_all()
    items.append(item)
    pub_store.save_all(items)
    return ok(_public(item, user))


@router.get("/{item_id}")
def get_publish_stream(item_id: str, user: dict = Depends(get_current_user)):
    item = pub_store.find_by_id(item_id)
    if not item:
        raise AppError(404, 40400, "资源不存在")
    _require_manage(item, user)
    return ok(_public(item, user))


@router.put("/{item_id}")
def update_publish_stream(
    item_id: str, body: PublishStreamUpdate, user: dict = Depends(get_current_user)
):
    items = pub_store.list_all()
    item = next((i for i in items if i.get("id") == item_id), None)
    if not item:
        raise AppError(404, 40400, "资源不存在")
    _require_manage(item, user)

    if body.name is not None:
        item["name"] = body.name.strip() or item.get("name") or "未命名推流"
    if body.publishIp is not None:
        ip = body.publishIp.strip()
        if not ip:
            raise AppError(400, 40000, "推流 IP 不能为空")
        item["publishIp"] = ip
    if body.streamKey is not None:
        sk = body.streamKey.strip()
        if not sk:
            raise AppError(400, 40000, "streamKey 不能为空")
        item["streamKey"] = sk
        # Keep mtxPath in sync when idle; live path may be updated by auth.
        if item.get("status") in ("init", "rejected", "disabled"):
            item["mtxPath"] = sk
    if body.resolution is not None:
        item["resolution"] = _validate_resolution(body.resolution)
    if body.bitrateKbps is not None:
        item["bitrateKbps"] = _validate_bitrate(body.bitrateKbps)
    if body.ingestUrl is not None:
        item["ingestUrl"] = body.ingestUrl.strip()

    if user.get("role") == "admin" and body.ownerUserId is not None:
        owner = users_store.find_by_id(body.ownerUserId)
        if not owner:
            raise AppError(404, 40400, "所属人不存在")
        item["ownerUserId"], item["ownerName"] = _owner_fields(owner)

    item["updatedAt"] = now_iso()
    pub_store.save_all(items)
    return ok(_public(item, user))


@router.post("/{item_id}/publish-key")
def regenerate_key(item_id: str, user: dict = Depends(get_current_user)):
    items = pub_store.list_all()
    item = next((i for i in items if i.get("id") == item_id), None)
    if not item:
        raise AppError(404, 40400, "资源不存在")
    _require_manage(item, user)
    item["publishKey"] = new_publish_key()
    item["updatedAt"] = now_iso()
    pub_store.save_all(items)
    return ok(_public(item, user))


@router.post("/{item_id}/disable")
def disable_publish_stream(item_id: str, user: dict = Depends(get_current_user)):
    item = pub_store.find_by_id(item_id)
    if not item:
        raise AppError(404, 40400, "资源不存在")
    _require_manage(item, user)
    conn_id = item.get("mtxConnId")
    path = item.get("mtxPath") or item.get("streamKey")
    op = _operator_name(user)

    def _patch(it: dict[str, Any]) -> None:
        it["status"] = "disabled"
        it["info"] = f"{op} 停用"
        it["mtxConnId"] = None
        it["updatedAt"] = now_iso()

    updated = pub_store.update_by_id(item_id, _patch)
    if not try_kick_conn(conn_id):
        try_kick_path(path)
    return ok(_public(updated or item, user))


@router.post("/{item_id}/enable")
def enable_publish_stream(item_id: str, user: dict = Depends(get_current_user)):
    item = pub_store.find_by_id(item_id)
    if not item:
        raise AppError(404, 40400, "资源不存在")
    _require_manage(item, user)
    if (item.get("status") or "") != "disabled":
        raise AppError(400, 40000, "仅停用状态可启用")
    op = _operator_name(user)

    def _patch(it: dict[str, Any]) -> None:
        it["status"] = "init"
        it["info"] = f"{op} 启用"
        it["mtxConnId"] = None
        it["updatedAt"] = now_iso()

    updated = pub_store.update_by_id(item_id, _patch)
    return ok(_public(updated or item, user))


@router.delete("/{item_id}")
def delete_publish_stream(item_id: str, user: dict = Depends(get_current_user)):
    items = pub_store.list_all()
    item = next((i for i in items if i.get("id") == item_id), None)
    if not item:
        raise AppError(404, 40400, "资源不存在")
    _require_manage(item, user)
    if item.get("mtxConnId") or item.get("mtxPath"):
        if not try_kick_conn(item.get("mtxConnId")):
            try_kick_path(item.get("mtxPath") or item.get("streamKey"))
    pub_store.save_all([i for i in items if i.get("id") != item_id])
    return ok(None)

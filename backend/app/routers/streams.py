import jwt
from fastapi import APIRouter, Depends, Query

from app.config import get_settings
from app.crypto.passwords import hash_password, verify_password
from app.crypto.play_url import normalize_play_path_prefix, sign_play_url
from app.crypto.tokens import create_play_session_token, decode_token
from app.deps import get_current_user, require_admin
from app.errors import AppError, ok
from app.mediamtx import list_media_paths
from app.schemas import PlayRefreshRequest, PlayRequest, StreamCreate, StreamUpdate
from app.store import streams as streams_store
from app.util_id import new_id
from app.util_time import from_unix, now_iso

router = APIRouter(prefix="/api/streams", tags=["streams"])


def _list_item(stream: dict, *, admin: bool) -> dict:
    item = {
        "id": stream["id"],
        "name": stream["name"],
        "creatorName": stream.get("creatorName"),
        "enabled": stream.get("enabled", True),
        "createdAt": stream["createdAt"],
        "updatedAt": stream["updatedAt"],
    }
    if admin:
        item.update(
            {
                "creatorUserId": stream.get("creatorUserId"),
                "ingestUrl": stream.get("ingestUrl"),
                "streamKey": stream.get("streamKey"),
                "playPathPrefix": stream.get("playPathPrefix"),
            }
        )
    return item


def _admin_detail(stream: dict) -> dict:
    return _list_item(stream, admin=True)


def _build_play_info(stream: dict, user: dict) -> dict:
    session = create_play_session_token(user_id=user["id"], stream_id=stream["id"])
    prefix = stream.get("playPathPrefix")
    if not prefix:
        return {
            "streamId": stream["id"],
            "name": stream["name"],
            "protocol": "hls",
            "playUrl": None,
            "expiresAt": None,
            "expiresIn": 0,
            "refreshAfter": 0,
            "status": "not_configured",
            "playSessionToken": session,
        }
    play_url, exp, expires_in, refresh_after = sign_play_url(prefix)
    # crude live check: if path configured we mark live; real probe optional
    status = "live" if stream.get("enabled", True) else "offline"
    return {
        "streamId": stream["id"],
        "name": stream["name"],
        "protocol": "hls",
        "playUrl": play_url,
        "expiresAt": from_unix(exp),
        "expiresIn": expires_in,
        "refreshAfter": refresh_after,
        "status": status,
        "playSessionToken": session,
    }


@router.get("")
def list_streams(q: str | None = Query(default=None), user: dict = Depends(get_current_user)):
    is_admin = user.get("role") == "admin"
    streams = streams_store.list_streams()
    if not is_admin:
        streams = [s for s in streams if s.get("enabled", True)]
    if q:
        needle = q.lower()
        streams = [
            s
            for s in streams
            if needle in (s.get("name") or "").lower() or needle in (s.get("creatorName") or "").lower()
        ]
    return ok([_list_item(s, admin=is_admin) for s in streams])


@router.post("")
def create_stream(body: StreamCreate, admin: dict = Depends(require_admin)):
    settings = get_settings()
    now = now_iso()
    stream = {
        "id": new_id("str"),
        "name": body.name or "未命名直播",
        "creatorUserId": admin["id"],
        "creatorName": admin.get("displayName") or admin["username"],
        "playPasswordHash": hash_password(settings.default_stream_play_password),
        "ingestUrl": None,
        "streamKey": None,
        "playPathPrefix": None,
        "enabled": True,
        "createdAt": now,
        "updatedAt": now,
    }
    streams = streams_store.list_streams()
    streams.append(stream)
    streams_store.save_streams(streams)
    return ok(_admin_detail(stream))


@router.get("/media-paths")
def media_paths(admin: dict = Depends(require_admin)):
    """List paths currently known by MediaMTX (admin)."""
    _ = admin
    return ok(list_media_paths())


@router.get("/{stream_id}")
def get_stream(stream_id: str, admin: dict = Depends(require_admin)):
    _ = admin
    stream = streams_store.find_by_id(stream_id)
    if not stream:
        raise AppError(404, 40400, "资源不存在")
    return ok(_admin_detail(stream))


@router.put("/{stream_id}")
def update_stream(stream_id: str, body: StreamUpdate, admin: dict = Depends(require_admin)):
    _ = admin
    streams = streams_store.list_streams()
    stream = next((s for s in streams if s["id"] == stream_id), None)
    if not stream:
        raise AppError(404, 40400, "资源不存在")
    if body.name is not None:
        stream["name"] = body.name
    if body.ingestUrl is not None:
        stream["ingestUrl"] = body.ingestUrl
    if body.streamKey is not None:
        stream["streamKey"] = body.streamKey
    if body.playPathPrefix is not None:
        stream["playPathPrefix"] = normalize_play_path_prefix(body.playPathPrefix) or None
    if body.playPassword is not None:
        if body.playPassword == "":
            raise AppError(400, 40001, "不能清空流播放密码")
        stream["playPasswordHash"] = hash_password(body.playPassword)
    if body.enabled is not None:
        stream["enabled"] = body.enabled
    stream["updatedAt"] = now_iso()
    streams_store.save_streams(streams)
    return ok(_admin_detail(stream))


@router.delete("/{stream_id}")
def delete_stream(stream_id: str, admin: dict = Depends(require_admin)):
    _ = admin
    streams = streams_store.list_streams()
    if not any(s["id"] == stream_id for s in streams):
        raise AppError(404, 40400, "资源不存在")
    streams_store.save_streams([s for s in streams if s["id"] != stream_id])
    return ok(None)


@router.post("/{stream_id}/play")
def play_stream(stream_id: str, body: PlayRequest, user: dict = Depends(get_current_user)):
    stream = streams_store.find_by_id(stream_id)
    if not stream:
        raise AppError(404, 40400, "资源不存在")
    if not stream.get("enabled", True) and user.get("role") != "admin":
        raise AppError(403, 40302, "流不可用")
    if not verify_password(body.playPassword, stream["playPasswordHash"]):
        raise AppError(403, 40301, "流播放密码错误")
    return ok(_build_play_info(stream, user))


@router.post("/{stream_id}/play/refresh")
def refresh_play(stream_id: str, body: PlayRefreshRequest, user: dict = Depends(get_current_user)):
    try:
        payload = decode_token(body.playSessionToken, "play_session")
    except jwt.PyJWTError:
        raise AppError(403, 40300, "播放会话无效或已过期") from None
    if payload.get("sub") != user["id"] or payload.get("streamId") != stream_id:
        raise AppError(403, 40300, "播放会话无效或已过期")
    stream = streams_store.find_by_id(stream_id)
    if not stream:
        raise AppError(404, 40400, "资源不存在")
    return ok(_build_play_info(stream, user))

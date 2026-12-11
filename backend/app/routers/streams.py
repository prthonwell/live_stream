"""直播房间 API（/api/streams）与播放/聊天/心跳。"""

import jwt
from fastapi import APIRouter, Depends, Query

from app.config import get_settings
from app.crypto.passwords import hash_password, verify_password
from app.crypto.play_url import sign_play_url
from app.crypto.tokens import create_play_session_token, decode_token
from app.deps import get_current_user, require_admin, require_publisher
from app.errors import AppError, ok
from app.mediamtx import (
    kick_publish_by_path,
    kick_rtmp_connection,
    list_media_paths,
    list_rtmp_connections,
)
from app.permissions import can_manage_stream
from app.avatars import avatar_url
from app.room_chat import MAX_TEXT_LEN, room_chat
from app.room_viewers import room_viewers
from app.schemas import ChatSendRequest, PlayRefreshRequest, PlayRequest, StreamCreate, StreamUpdate
from app.store import live_rooms as streams_store
from app.store import publish_streams as pub_store
from app.store import users as users_store
from app.util_id import new_id
from app.util_time import from_unix, now_iso

router = APIRouter(prefix="/api/streams", tags=["streams"])


def _creator_public(stream: dict) -> dict:
    creator_id = stream.get("creatorUserId")
    creator = users_store.find_by_id(creator_id) if creator_id else None
    if creator:
        name = creator.get("displayName") or creator.get("username") or stream.get("creatorName") or "房主"
        return {
            "creatorUserId": creator_id,
            "creatorName": name,
            "creatorAvatarUrl": avatar_url(creator),
        }
    return {
        "creatorUserId": creator_id,
        "creatorName": stream.get("creatorName") or "房主",
        "creatorAvatarUrl": "/api/avatars/default.svg",
    }


def _bound_publish(stream: dict) -> dict | None:
    pub_id = (stream.get("publishStreamId") or "").strip()
    if not pub_id:
        return None
    return pub_store.find_by_id(pub_id)


def _list_item(stream: dict, *, privileged: bool) -> dict:
    item = {
        "id": stream["id"],
        "name": stream["name"],
        **_creator_public(stream),
        "enabled": stream.get("enabled", True),
        "viewerCount": room_viewers.viewer_count(stream["id"]),
        "createdAt": stream["createdAt"],
        "updatedAt": stream["updatedAt"],
    }
    if privileged:
        pub = _bound_publish(stream)
        item.update(
            {
                "publishStreamId": stream.get("publishStreamId"),
                "publishStreamName": (pub or {}).get("name") or None,
                "publishStreamStatus": (pub or {}).get("status"),
                "ingestUrl": (pub or {}).get("ingestUrl"),
                "streamKey": (pub or {}).get("streamKey"),
                "mtxPath": (pub or {}).get("mtxPath") or (pub or {}).get("streamKey"),
                "playPathPrefix": pub_store.play_path_prefix(pub),
            }
        )
    return item


def _detail(stream: dict) -> dict:
    return _list_item(stream, privileged=True)


def _require_manage(stream: dict, user: dict) -> None:
    if not can_manage_stream(stream, user):
        raise AppError(403, 40300, "无权限")


def _resolve_publish_stream_id(pub_id: str | None, user: dict) -> str | None:
    if pub_id is None:
        return None
    clean = pub_id.strip()
    if not clean:
        return None
    pub = pub_store.find_by_id(clean)
    if not pub:
        raise AppError(404, 40400, "推流不存在")
    if (pub.get("status") or "") == "disabled":
        raise AppError(400, 40000, "推流已停用")
    if (pub.get("status") or "") != "activated":
        raise AppError(400, 40000, "只能绑定已激活（activated）的推流")
    if user.get("role") != "admin" and pub.get("ownerUserId") != user.get("id"):
        raise AppError(403, 40300, "只能绑定自己的推流")
    return clean


def _build_play_info(stream: dict, user: dict) -> dict:
    session = create_play_session_token(user_id=user["id"], stream_id=stream["id"])
    presence = room_viewers.touch(stream["id"], user)
    creator = _creator_public(stream)
    prefix = pub_store.play_path_prefix(_bound_publish(stream))
    if not prefix:
        return {
            "streamId": stream["id"],
            "name": stream["name"],
            **creator,
            "protocol": "hls",
            "playUrl": None,
            "expiresAt": None,
            "expiresIn": 0,
            "refreshAfter": 0,
            "status": "not_configured",
            "playSessionToken": session,
            "viewerCount": presence["viewerCount"],
        }
    play_url, exp, expires_in, refresh_after = sign_play_url(prefix)
    # crude live check: if path configured we mark live; real probe optional
    status = "live" if stream.get("enabled", True) else "offline"
    return {
        "streamId": stream["id"],
        "name": stream["name"],
        **creator,
        "protocol": "hls",
        "playUrl": play_url,
        "expiresAt": from_unix(exp),
        "expiresIn": expires_in,
        "refreshAfter": refresh_after,
        "status": status,
        "playSessionToken": session,
        "viewerCount": presence["viewerCount"],
    }


def _require_play_session(stream_id: str, play_session_token: str, user: dict) -> None:
    try:
        payload = decode_token(play_session_token, "play_session")
    except jwt.PyJWTError:
        raise AppError(403, 40300, "播放会话无效或已过期") from None
    if payload.get("sub") != user["id"] or payload.get("streamId") != stream_id:
        raise AppError(403, 40300, "播放会话无效或已过期")


@router.get("")
def list_streams(q: str | None = Query(default=None), user: dict = Depends(get_current_user)):
    is_admin = user.get("role") == "admin"
    streams = streams_store.list_streams()
    if not is_admin:
        streams = [s for s in streams if s.get("enabled", True)]
    if q:
        needle = q.lower()
        filtered = []
        for s in streams:
            creator = _creator_public(s)
            if needle in (s.get("name") or "").lower() or needle in (creator["creatorName"] or "").lower():
                filtered.append(s)
        streams = filtered
    return ok([_list_item(s, privileged=can_manage_stream(s, user)) for s in streams])


@router.post("")
def create_stream(body: StreamCreate, user: dict = Depends(require_publisher)):
    streams = streams_store.list_streams()
    if any(s.get("creatorUserId") == user["id"] for s in streams):
        raise AppError(400, 40000, "每人只能创建一个房间")
    settings = get_settings()
    now = now_iso()
    stream = {
        "id": new_id("str"),
        "name": body.name or "未命名直播",
        "creatorUserId": user["id"],
        "creatorName": user.get("displayName") or user["username"],
        "playPasswordHash": hash_password(settings.default_stream_play_password),
        "publishStreamId": None,
        "enabled": True,
        "createdAt": now,
        "updatedAt": now,
    }
    streams.append(stream)
    streams_store.save_streams(streams)
    return ok(_detail(stream))


@router.get("/media-paths")
def media_paths(user: dict = Depends(require_publisher)):
    """List MediaMTX paths. Non-admin publishers filtered by their publish_streams IPs."""
    if user.get("role") == "admin":
        return ok(list_media_paths())
    ips = pub_store.publish_ips_of_owner(user["id"])
    if not ips:
        return ok([])
    return ok(list_media_paths(publish_ips=ips))


@router.get("/rtmp-conns")
def rtmp_conns(admin: dict = Depends(require_admin)):
    """Admin: all MediaMTX RTMP connections (including idle / failed publish attempts)."""
    _ = admin
    return ok(list_rtmp_connections())


@router.post("/rtmp-conns/{conn_id}/kick")
def kick_rtmp_conn(conn_id: str, admin: dict = Depends(require_admin)):
    """Admin: actively disconnect one RTMP connection on MediaMTX."""
    _ = admin
    kick_rtmp_connection(conn_id)
    return ok({"id": conn_id})


@router.post("/media-paths/kick")
def kick_media_path(name: str = Query(...), admin: dict = Depends(require_admin)):
    """Admin: disconnect the publisher currently bound to a MediaMTX path."""
    _ = admin
    return ok(kick_publish_by_path(name))


@router.get("/{stream_id}")
def get_stream(stream_id: str, user: dict = Depends(get_current_user)):
    stream = streams_store.find_by_id(stream_id)
    if not stream:
        raise AppError(404, 40400, "资源不存在")
    _require_manage(stream, user)
    return ok(_detail(stream))


@router.put("/{stream_id}")
def update_stream(stream_id: str, body: StreamUpdate, user: dict = Depends(get_current_user)):
    streams = streams_store.list_streams()
    stream = next((s for s in streams if s["id"] == stream_id), None)
    if not stream:
        raise AppError(404, 40400, "资源不存在")
    _require_manage(stream, user)
    patch = body.model_dump(exclude_unset=True)
    if "name" in patch and body.name is not None:
        stream["name"] = body.name
    if "publishStreamId" in patch:
        stream["publishStreamId"] = _resolve_publish_stream_id(body.publishStreamId, user)
    if body.playPassword is not None:
        if body.playPassword == "":
            raise AppError(400, 40001, "不能清空流播放密码")
        stream["playPasswordHash"] = hash_password(body.playPassword)
    if body.enabled is not None:
        stream["enabled"] = body.enabled
    stream["updatedAt"] = now_iso()
    streams_store.save_streams(streams)
    return ok(_detail(stream))


@router.delete("/{stream_id}")
def delete_stream(stream_id: str, user: dict = Depends(get_current_user)):
    streams = streams_store.list_streams()
    stream = next((s for s in streams if s["id"] == stream_id), None)
    if not stream:
        raise AppError(404, 40400, "资源不存在")
    _require_manage(stream, user)
    streams_store.save_streams([s for s in streams if s["id"] != stream_id])
    room_viewers.clear_stream(stream_id)
    room_chat.clear_stream(stream_id)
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
    _require_play_session(stream_id, body.playSessionToken, user)
    stream = streams_store.find_by_id(stream_id)
    if not stream:
        raise AppError(404, 40400, "资源不存在")
    return ok(_build_play_info(stream, user))


@router.post("/{stream_id}/heartbeat")
def heartbeat(stream_id: str, body: PlayRefreshRequest, user: dict = Depends(get_current_user)):
    """Renew room presence (TTL 60s). Frontend should call on enter and every ~30s."""
    _require_play_session(stream_id, body.playSessionToken, user)
    stream = streams_store.find_by_id(stream_id)
    if not stream:
        raise AppError(404, 40400, "资源不存在")
    if not stream.get("enabled", True) and user.get("role") != "admin":
        raise AppError(403, 40302, "流不可用")
    presence = room_viewers.touch(stream_id, user)
    return ok(
        {
            "streamId": stream_id,
            "viewerCount": presence["viewerCount"],
            "ttlSec": presence["ttlSec"],
            "viewers": room_viewers.list_viewers(stream_id),
        }
    )


@router.get("/{stream_id}/viewers")
def list_room_viewers(stream_id: str, user: dict = Depends(get_current_user)):
    _ = user
    stream = streams_store.find_by_id(stream_id)
    if not stream:
        raise AppError(404, 40400, "资源不存在")
    viewers = room_viewers.list_viewers(stream_id)
    return ok({"streamId": stream_id, "viewerCount": len(viewers), "viewers": viewers})


def _require_stream_for_chat(stream_id: str, user: dict) -> dict:
    stream = streams_store.find_by_id(stream_id)
    if not stream:
        raise AppError(404, 40400, "资源不存在")
    if not stream.get("enabled", True) and user.get("role") != "admin":
        raise AppError(403, 40302, "流不可用")
    return stream


@router.get("/{stream_id}/chat")
def list_chat(
    stream_id: str,
    afterId: str | None = Query(default=None),
    playSessionToken: str | None = Query(default=None),
    user: dict = Depends(get_current_user),
):
    if not playSessionToken:
        raise AppError(400, 40000, "参数错误")
    _require_play_session(stream_id, playSessionToken, user)
    _require_stream_for_chat(stream_id, user)
    messages = room_chat.list_after(stream_id, afterId)
    return ok({"streamId": stream_id, "messages": messages})


@router.post("/{stream_id}/chat")
def send_chat(stream_id: str, body: ChatSendRequest, user: dict = Depends(get_current_user)):
    _require_play_session(stream_id, body.playSessionToken, user)
    _require_stream_for_chat(stream_id, user)
    text = (body.text or "").strip()
    if not text:
        raise AppError(400, 40000, "消息不能为空")
    if len(text) > MAX_TEXT_LEN:
        raise AppError(400, 40000, f"消息不能超过 {MAX_TEXT_LEN} 字")
    # Being able to chat also counts as presence renewal.
    room_viewers.touch(stream_id, user)
    msg = room_chat.append(stream_id, user, text)
    return ok(msg)

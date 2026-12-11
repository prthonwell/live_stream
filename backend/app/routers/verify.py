"""Internal helpers: Nginx play-URL auth + MediaMTX publish auth."""

from urllib.parse import parse_qs

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response

from app.crypto.play_url import play_path_prefix_from_request_path, verify_play_signature
from app.permissions import ip_in_allowlist, user_can_publish
from app.publish_probe import enqueue
from app.store import publish_streams as pub_store
from app.store import users as users_store
from app.util_time import now_iso

router = APIRouter(tags=["internal"])


@router.get("/api/internal/verify-play")
def verify_play(request: Request, exp: int | None = Query(default=None), sig: str | None = Query(default=None)):
    # Prefer original URI from nginx auth_request
    uri = request.headers.get("x-original-uri") or request.url.path
    path = uri.split("?", 1)[0]
    prefix = play_path_prefix_from_request_path(path)

    if exp is None or not sig:
        q = request.query_params
        try:
            exp = int(q.get("exp", "0"))
        except ValueError:
            exp = 0
        sig = q.get("sig") or ""

    if not prefix or not exp or not sig or not verify_play_signature(prefix, exp, sig):
        return Response(status_code=403)
    return Response(status_code=200)


def _extract_publish_key(body: dict) -> str:
    password = (body.get("password") or body.get("token") or "").strip()
    if password:
        return password
    query = body.get("query") or ""
    qs = parse_qs(query, keep_blank_values=False)
    for key in ("pass", "password", "token", "publishKey"):
        vals = qs.get(key) or []
        if vals and vals[0].strip():
            return vals[0].strip()
    return ""


def _path_tail(path: str | None) -> str:
    clean = (path or "").strip().strip("/")
    if not clean:
        return ""
    return clean.split("/")[-1]


def _normalize_mtx_path(path: str | None) -> str:
    return (path or "").strip().strip("/")


def _note_info(pub_id: str, message: str) -> None:
    def _patch(it: dict) -> None:
        it["info"] = message
        it["updatedAt"] = now_iso()

    pub_store.update_by_id(pub_id, _patch)


@router.post("/api/internal/mediamtx-auth")
async def mediamtx_auth(request: Request):
    """
    MediaMTX external HTTP auth for publish via publish_streams.
    On success: status=testing, store mtxPath/mtxConnId, enqueue probe, return 200 quickly.
    """
    try:
        body = await request.json()
    except Exception:
        return Response(status_code=403)

    if not isinstance(body, dict):
        return Response(status_code=403)

    action = (body.get("action") or "").strip().lower()
    if action != "publish":
        return Response(status_code=403)

    publish_key = _extract_publish_key(body)
    if not publish_key:
        return Response(status_code=403)

    client_ip = body.get("ip")
    raw_path = _normalize_mtx_path(body.get("path"))
    path_tail = _path_tail(raw_path)
    conn_id = body.get("id")
    if conn_id is not None:
        conn_id = str(conn_id).strip() or None

    pub = pub_store.find_by_publish_key(publish_key)
    if not pub:
        return Response(status_code=403)

    status = pub.get("status") or "init"
    if status == "disabled":
        return Response(status_code=403)

    owner = users_store.find_by_id(pub.get("ownerUserId") or "")
    if not owner or not owner.get("enabled", False) or not user_can_publish(owner):
        return Response(status_code=403)

    expected_ip = (pub.get("publishIp") or "").strip()
    if not expected_ip or not ip_in_allowlist(client_ip, [expected_ip]):
        _note_info(pub["id"], f"系统 鉴权失败 IP不符 客户端={client_ip} 允许={expected_ip}")
        return Response(status_code=403)

    expected_key = (pub.get("streamKey") or "").strip()
    expected_path = (pub.get("mtxPath") or expected_key or "").strip().strip("/")
    if expected_key and path_tail and path_tail != expected_key:
        _note_info(pub["id"], f"系统 鉴权失败 path不符 实际={raw_path} 要求streamKey={expected_key}")
        return Response(status_code=403)
    if expected_path and raw_path and raw_path != expected_path and path_tail != expected_path:
        # Allow path == streamKey when mtxPath equals streamKey
        if raw_path != expected_key:
            _note_info(pub["id"], f"系统 鉴权失败 path不符 实际={raw_path} 要求={expected_path}")
            return Response(status_code=403)

    mtx_path = raw_path or expected_path or expected_key

    def _to_testing(it: dict) -> None:
        it["status"] = "testing"
        it["mtxPath"] = mtx_path
        it["mtxConnId"] = conn_id
        it["info"] = "系统 鉴权通过，抽检中"
        it["updatedAt"] = now_iso()

    pub_store.update_by_id(pub["id"], _to_testing)
    enqueue(pub["id"], retry_count=0, delay_sec=5.0, mtx_conn_id=conn_id)
    return Response(status_code=200)

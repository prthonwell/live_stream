"""Internal helpers: Nginx play-URL auth + MediaMTX publish auth."""

from urllib.parse import parse_qs

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response

from app.crypto.play_url import play_path_prefix_from_request_path, verify_play_signature
from app.permissions import ip_in_allowlist, publish_ips_of, user_can_publish
from app.store import users as users_store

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


@router.post("/api/internal/mediamtx-auth")
async def mediamtx_auth(request: Request):
    """
    MediaMTX external HTTP auth.
    Allow publish only when publishKey matches a canPublish user and IP ∈ publishIps.
    read/playback should be excluded in mediamtx.yml (Nginx already gates HLS).
    """
    try:
        body = await request.json()
    except Exception:
        return Response(status_code=403)

    if not isinstance(body, dict):
        return Response(status_code=403)

    action = (body.get("action") or "").strip().lower()
    if action != "publish":
        # Defensive: only publish is intended to hit this endpoint.
        return Response(status_code=403)

    publish_key = _extract_publish_key(body)
    if not publish_key:
        return Response(status_code=403)

    user = users_store.find_by_publish_key(publish_key)
    if not user or not user.get("enabled", False) or not user_can_publish(user):
        return Response(status_code=403)

    ips = publish_ips_of(user)
    if not ips or not ip_in_allowlist(body.get("ip"), ips):
        return Response(status_code=403)

    return Response(status_code=200)

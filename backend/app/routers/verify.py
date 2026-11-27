"""Internal helper for Nginx auth_request to validate play URL signatures."""

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response

from app.crypto.play_url import verify_play_signature

router = APIRouter(tags=["internal"])


@router.get("/api/internal/verify-play")
def verify_play(request: Request, exp: int | None = Query(default=None), sig: str | None = Query(default=None)):
    # Prefer original URI from nginx auth_request
    uri = request.headers.get("x-original-uri") or request.url.path
    path = uri.split("?", 1)[0]
    # Derive path prefix: /live/foo.m3u8 or /live/foo-001.ts -> /live/foo
    if path.endswith(".m3u8"):
        prefix = path[: -len(".m3u8")]
    else:
        # strip trailing segment after last - or keep directory style /live/name/...
        base = path.rsplit("/", 1)[0]
        name = path.rsplit("/", 1)[-1]
        stem = name.split("-", 1)[0].split(".", 1)[0]
        prefix = f"{base}/{stem}" if base else f"/{stem}"

    if exp is None or not sig:
        q = request.query_params
        try:
            exp = int(q.get("exp", "0"))
        except ValueError:
            exp = 0
        sig = q.get("sig") or ""

    if not exp or not sig or not verify_play_signature(prefix, exp, sig):
        return Response(status_code=403)
    return Response(status_code=200)

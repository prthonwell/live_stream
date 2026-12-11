"""HLS 播放 URL 的 HMAC 签名与验签。"""

import hashlib
import hmac
import time
from urllib.parse import urlencode

from app.config import get_settings


def normalize_play_path_prefix(path_prefix: str) -> str:
    """Directory-style HLS root, e.g. /live/movie (no trailing slash)."""
    prefix = (path_prefix or "").strip()
    if not prefix:
        return ""
    if not prefix.startswith("/"):
        prefix = f"/{prefix}"
    return prefix.rstrip("/")


def sign_play_url(path_prefix: str) -> tuple[str, int, int, int]:
    """Return (absolute_play_url, exp, expires_in, refresh_after).

    playUrl points at MediaMTX-style HLS: {playPathPrefix}/index.m3u8
    Signature still covers the directory prefix only.
    """
    settings = get_settings()
    prefix = normalize_play_path_prefix(path_prefix)
    ttl = settings.play_url_ttl_sec
    exp = int(time.time()) + ttl
    msg = f"GET\n{prefix}\n{exp}".encode()
    sig = hmac.new(settings.play_url_secret.encode(), msg, hashlib.sha256).hexdigest()
    path = f"{prefix}/index.m3u8"
    qs = urlencode({"exp": exp, "sig": sig})
    url = f"{settings.public_base_url.rstrip('/')}{path}?{qs}"
    return url, exp, ttl, settings.play_url_refresh_after_sec


def verify_play_signature(path_prefix: str, exp: int, sig: str) -> bool:
    settings = get_settings()
    prefix = normalize_play_path_prefix(path_prefix)
    if exp < int(time.time()):
        return False
    msg = f"GET\n{prefix}\n{exp}".encode()
    expected = hmac.new(settings.play_url_secret.encode(), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


def play_path_prefix_from_request_path(path: str) -> str:
    """Map request path under a stream dir back to playPathPrefix.

    /live/movie/index.m3u8 -> /live/movie
    /live/movie/seg.ts     -> /live/movie
    """
    path = (path or "").split("?", 1)[0]
    if path.endswith("/index.m3u8"):
        return normalize_play_path_prefix(path[: -len("/index.m3u8")])
    # segments / init files live under the same directory
    parent = path.rsplit("/", 1)[0]
    return normalize_play_path_prefix(parent)

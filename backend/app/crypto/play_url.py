import hashlib
import hmac
import time
from urllib.parse import urlencode

from app.config import get_settings


def sign_play_url(path_prefix: str) -> tuple[str, int, int, int]:
    """Return (absolute_play_url, exp, expires_in, refresh_after)."""
    settings = get_settings()
    ttl = settings.play_url_ttl_sec
    exp = int(time.time()) + ttl
    msg = f"GET\n{path_prefix}\n{exp}".encode()
    sig = hmac.new(settings.play_url_secret.encode(), msg, hashlib.sha256).hexdigest()
    path = f"{path_prefix}.m3u8"
    qs = urlencode({"exp": exp, "sig": sig})
    url = f"{settings.public_base_url.rstrip('/')}{path}?{qs}"
    return url, exp, ttl, settings.play_url_refresh_after_sec


def verify_play_signature(path_prefix: str, exp: int, sig: str) -> bool:
    settings = get_settings()
    if exp < int(time.time()):
        return False
    msg = f"GET\n{path_prefix}\n{exp}".encode()
    expected = hmac.new(settings.play_url_secret.encode(), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)

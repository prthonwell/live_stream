"""Local avatar files under DATA_DIR/avatars. Null/missing → default.svg."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import UploadFile

from app.config import get_settings
from app.errors import AppError

DEFAULT_AVATAR_NAME = "default.svg"
MAX_AVATAR_BYTES = 1 * 1024 * 1024
ALLOWED_AVATAR_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/svg+xml": ".svg",
}

_DEFAULT_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
  <rect width="128" height="128" rx="64" fill="#2a2a30"/>
  <circle cx="64" cy="48" r="24" fill="#8a8a96"/>
  <path d="M24 108c8-22 28-34 40-34s32 12 40 34" fill="#8a8a96"/>
</svg>
"""


def avatars_dir() -> Path:
    path = get_settings().data_dir / "avatars"
    path.mkdir(parents=True, exist_ok=True)
    default = path / DEFAULT_AVATAR_NAME
    if not default.exists():
        default.write_text(_DEFAULT_SVG, encoding="utf-8")
    return path


def default_avatar_relpath() -> str:
    return f"avatars/{DEFAULT_AVATAR_NAME}"


def avatar_relpath(user: dict) -> str:
    raw = (user.get("avatar") or "").strip()
    if not raw:
        return default_avatar_relpath()
    # Normalize to avatars/<file>
    name = Path(raw.replace("\\", "/")).name
    if not name or name == "." or name == "..":
        return default_avatar_relpath()
    return f"avatars/{name}"


def avatar_url(user: dict) -> str:
    name = Path(avatar_relpath(user)).name
    return f"/api/avatars/{name}"


def is_custom_avatar(user: dict) -> bool:
    raw = (user.get("avatar") or "").strip()
    if not raw:
        return False
    return Path(raw.replace("\\", "/")).name != DEFAULT_AVATAR_NAME


def delete_avatar_file(user: dict) -> None:
    if not is_custom_avatar(user):
        return
    path = get_settings().data_dir / avatar_relpath(user)
    try:
        if path.is_file() and path.name != DEFAULT_AVATAR_NAME:
            path.unlink()
    except OSError:
        pass


async def save_avatar_upload(user_id: str, upload: UploadFile, *, previous: dict | None = None) -> str:
    """Validate and write avatar; return relative path under data_dir (avatars/...)."""
    content_type = (upload.content_type or "").split(";")[0].strip().lower()
    ext = ALLOWED_AVATAR_TYPES.get(content_type)
    if not ext:
        # Fallback by filename extension
        suffix = Path(upload.filename or "").suffix.lower()
        if suffix in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"}:
            ext = ".jpg" if suffix == ".jpeg" else suffix
        else:
            raise AppError(400, 40000, "头像仅支持 jpg/png/webp/gif/svg")

    data = await upload.read()
    if not data:
        raise AppError(400, 40000, "头像文件为空")
    if len(data) > MAX_AVATAR_BYTES:
        raise AppError(400, 40000, "头像不能超过 1MB")

    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", user_id) or "user"
    filename = f"{safe_id}{ext}"
    dest = avatars_dir() / filename
    dest.write_bytes(data)

    if previous and is_custom_avatar(previous):
        old = get_settings().data_dir / avatar_relpath(previous)
        if old.resolve() != dest.resolve() and old.is_file() and old.name != DEFAULT_AVATAR_NAME:
            try:
                old.unlink()
            except OSError:
                pass

    return f"avatars/{filename}"

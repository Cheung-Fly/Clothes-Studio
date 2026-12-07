from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode

_ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def media_root(settings: Settings) -> Path:
    root = Path(settings.media_root).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


async def save_door_photo(settings: Settings, order_no: str, upload: UploadFile) -> str:
    suffix = _ALLOWED_TYPES.get(upload.content_type or "")
    if suffix is None:
        raise DomainError(ErrorCode.INVALID_PARAM, "仅支持 JPG / PNG / WebP 图片")

    data = await upload.read(settings.max_upload_bytes + 1)
    if not data:
        raise DomainError(ErrorCode.INVALID_PARAM, "图片内容为空")
    if len(data) > settings.max_upload_bytes:
        raise DomainError(ErrorCode.INVALID_PARAM, "图片不能超过 5MB")

    relative = Path("orders") / order_no / f"door_{uuid4().hex}{suffix}"
    absolute = media_root(settings) / relative
    absolute.parent.mkdir(parents=True, exist_ok=True)
    absolute.write_bytes(data)
    return relative.as_posix()


def resolve_photo_path(settings: Settings, relative: str) -> Path:
    root = media_root(settings)
    candidate = (root / relative).resolve()
    if root != candidate and root not in candidate.parents:
        raise DomainError(ErrorCode.NOT_FOUND, "照片不存在")
    if not candidate.is_file():
        raise DomainError(ErrorCode.NOT_FOUND, "照片不存在")
    return candidate

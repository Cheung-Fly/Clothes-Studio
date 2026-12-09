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


async def save_merchant_license(settings: Settings, user_id: int, upload: UploadFile) -> str:
    suffix = _ALLOWED_TYPES.get(upload.content_type or "")
    if suffix is None:
        raise DomainError(ErrorCode.INVALID_PARAM, "仅支持 JPG / PNG / WebP 资质图片")

    data = await upload.read(settings.max_upload_bytes + 1)
    if not data:
        raise DomainError(ErrorCode.INVALID_PARAM, "资质文件内容为空")
    if len(data) > settings.max_upload_bytes:
        raise DomainError(ErrorCode.INVALID_PARAM, "资质图片不能超过 5MB")

    relative = Path("merchants") / str(user_id) / f"license_{uuid4().hex}{suffix}"
    absolute = Path(settings.media_root).expanduser().resolve() / relative  # noqa: ASYNC240
    absolute.parent.mkdir(parents=True, exist_ok=True)
    absolute.write_bytes(data)
    return relative.as_posix()


def resolve_media(settings: Settings, relative: str) -> Path:
    root = Path(settings.media_root).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    candidate = (root / relative).resolve()
    if root != candidate and root not in candidate.parents:
        raise DomainError(ErrorCode.NOT_FOUND, "文件不存在")
    if not candidate.is_file():
        raise DomainError(ErrorCode.NOT_FOUND, "文件不存在")
    return candidate

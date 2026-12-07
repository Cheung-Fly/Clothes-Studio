from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode

_password_hash = PasswordHash.recommended()


def hash_password(raw: str) -> str:
    return _password_hash.hash(raw)


def verify_password(raw: str, hashed: str) -> bool:
    return _password_hash.verify(raw, hashed)


def _encode(
    subject: str,
    *,
    role: str,
    store_id: int | None,
    token_type: str,
    expires: timedelta,
    settings: Settings,
    jti: str | None = None,
) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": token_type,
        "iss": settings.app_name,
        "iat": now,
        "exp": now + expires,
    }
    if store_id is not None:
        payload["store_id"] = store_id
    if jti is not None:
        payload["jti"] = jti
    encoded: str = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return encoded


def create_access_token(
    subject: str, *, role: str, store_id: int | None, settings: Settings
) -> str:
    return _encode(
        subject,
        role=role,
        store_id=store_id,
        token_type="access",
        expires=timedelta(minutes=settings.access_token_minutes),
        settings=settings,
    )


def create_refresh_token(
    subject: str, *, role: str, store_id: int | None, jti: str, settings: Settings
) -> str:
    return _encode(
        subject,
        role=role,
        store_id=store_id,
        token_type="refresh",
        expires=timedelta(days=settings.refresh_token_days),
        settings=settings,
        jti=jti,
    )


def decode_token(
    token: str, *, settings: Settings, expected_type: str = "access"
) -> dict[str, Any]:
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.app_name,
        )
    except jwt.ExpiredSignatureError as exc:
        raise DomainError(ErrorCode.UNAUTHORIZED, "登录已过期，请重新登录") from exc
    except jwt.PyJWTError as exc:
        raise DomainError(ErrorCode.UNAUTHORIZED, "无效的凭证") from exc
    if payload.get("type") != expected_type:
        raise DomainError(ErrorCode.UNAUTHORIZED, "凭证类型不正确")
    return payload

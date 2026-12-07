from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)

settings = Settings(env="test", jwt_secret="unit-test-secret-key-0123456789abcdef")


def test_password_hash_roundtrip() -> None:
    hashed = hash_password("S3cret!pass")
    assert hashed != "S3cret!pass"
    assert verify_password("S3cret!pass", hashed)
    assert not verify_password("wrong-password", hashed)


def test_access_token_roundtrip() -> None:
    token = create_access_token("42", role="STUDENT", store_id=None, settings=settings)
    payload = decode_token(token, settings=settings)
    assert payload["sub"] == "42"
    assert payload["role"] == "STUDENT"
    assert payload["type"] == "access"


def test_staff_token_keeps_store_scope() -> None:
    token = create_access_token("7", role="STAFF", store_id=3, settings=settings)
    payload = decode_token(token, settings=settings)
    assert payload["store_id"] == 3


def test_refresh_token_not_accepted_as_access() -> None:
    token = create_refresh_token(
        "42", role="STUDENT", store_id=None, jti="jti-1", settings=settings
    )
    with pytest.raises(DomainError) as exc:
        decode_token(token, settings=settings)
    assert exc.value.code is ErrorCode.UNAUTHORIZED


def test_tampered_token_rejected() -> None:
    with pytest.raises(DomainError) as exc:
        decode_token("not-a-jwt", settings=settings)
    assert exc.value.code is ErrorCode.UNAUTHORIZED


def test_expired_token_rejected() -> None:
    issued = datetime.now(UTC) - timedelta(minutes=10)
    token = jwt.encode(
        {
            "sub": "42",
            "role": "STUDENT",
            "type": "access",
            "iss": settings.app_name,
            "iat": issued,
            "exp": issued + timedelta(minutes=1),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(DomainError) as exc:
        decode_token(token, settings=settings)
    assert exc.value.code is ErrorCode.UNAUTHORIZED

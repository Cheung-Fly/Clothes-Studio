from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_rejects_development_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(env="prod", jwt_secret="dev-only-secret-change-in-production")


def test_production_rejects_development_pii_key() -> None:
    with pytest.raises(ValidationError):
        Settings(env="prod", jwt_secret="a" * 40, pii_key="dev-only-pii-key")


def test_production_rejects_debug_mode() -> None:
    with pytest.raises(ValidationError):
        Settings(env="prod", debug=True, jwt_secret="a" * 40, pii_key="b" * 40)


def test_production_accepts_strong_secrets() -> None:
    settings = Settings(env="prod", jwt_secret="a" * 40, pii_key="b" * 40)
    assert settings.env == "prod"
    assert settings.debug is False


def test_local_allows_development_defaults() -> None:
    settings = Settings(env="local")
    assert settings.jwt_algorithm == "HS256"

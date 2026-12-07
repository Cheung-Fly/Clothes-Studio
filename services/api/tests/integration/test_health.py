from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

client = TestClient(create_app(Settings(env="test", jwt_secret="test-secret-key-for-unit-tests")))


def test_liveness() -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness() -> None:
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_meta_returns_version() -> None:
    response = client.get("/api/v1/meta")
    assert response.status_code == 200
    body = response.json()
    assert body["version"] == "0.1.0"
    assert body["env"] == "test"


def test_request_id_is_echoed() -> None:
    response = client.get("/healthz", headers={"X-Request-ID": "trace-123"})
    assert response.headers["X-Request-ID"] == "trace-123"


def test_request_id_is_generated_when_absent() -> None:
    response = client.get("/healthz")
    assert len(response.headers["X-Request-ID"]) == 36

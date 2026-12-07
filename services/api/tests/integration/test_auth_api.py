from __future__ import annotations

from httpx import AsyncClient

from tests.conftest import STUDENT_PASSWORD, STUDENT_PHONE

LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/auth/me"


async def _login(client: AsyncClient, account: str, password: str = STUDENT_PASSWORD):
    return await client.post(LOGIN_URL, json={"account": account, "password": password})


async def test_student_login_with_student_no(client: AsyncClient, seed: dict[str, int]) -> None:
    response = await _login(client, "20230001")
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 15 * 60
    assert body["access_token"]
    assert body["refresh_token"]


async def test_student_login_with_phone(client: AsyncClient, seed: dict[str, int]) -> None:
    response = await _login(client, STUDENT_PHONE)
    assert response.status_code == 200


async def test_wrong_password_rejected(client: AsyncClient, seed: dict[str, int]) -> None:
    response = await _login(client, "20230001", "wrong-password")
    assert response.status_code == 401
    assert response.json()["code"] == 40101


async def test_unknown_account_rejected(client: AsyncClient, seed: dict[str, int]) -> None:
    response = await _login(client, "nobody")
    assert response.status_code == 401


async def test_disabled_account_rejected(client: AsyncClient, seed: dict[str, int]) -> None:
    response = await _login(client, "20230099")
    assert response.status_code == 403


async def test_me_requires_token(client: AsyncClient, seed: dict[str, int]) -> None:
    response = await client.get(ME_URL)
    assert response.status_code == 401


async def test_me_returns_profile_with_masked_phone(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    token = (await _login(client, "20230001")).json()["access_token"]
    response = await client.get(ME_URL, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "STUDENT"
    assert body["display_name"] == "张三"
    assert body["phone_masked"] == "138****1234"
    assert body["store_id"] is None


async def test_staff_me_carries_store_scope(client: AsyncClient, seed: dict[str, int]) -> None:
    token = (await _login(client, "staff01")).json()["access_token"]
    response = await client.get(ME_URL, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["store_id"] == seed["store_id"]


async def test_refresh_rotates_token(client: AsyncClient, seed: dict[str, int]) -> None:
    first = (await _login(client, "20230001")).json()
    second = await client.post(REFRESH_URL, json={"refresh_token": first["refresh_token"]})
    assert second.status_code == 200
    assert second.json()["refresh_token"] != first["refresh_token"]


async def test_reused_refresh_token_revokes_session(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    first = (await _login(client, "20230001")).json()
    rotated = (
        await client.post(REFRESH_URL, json={"refresh_token": first["refresh_token"]})
    ).json()

    reused = await client.post(REFRESH_URL, json={"refresh_token": first["refresh_token"]})
    assert reused.status_code == 401

    # 重用检测会吊销该用户全部会话，新 token 也失效
    revoked = await client.post(REFRESH_URL, json={"refresh_token": rotated["refresh_token"]})
    assert revoked.status_code == 401


async def test_logout_revokes_refresh_token(client: AsyncClient, seed: dict[str, int]) -> None:
    tokens = (await _login(client, "20230001")).json()
    logout = await client.post(LOGOUT_URL, json={"refresh_token": tokens["refresh_token"]})
    assert logout.status_code == 204

    response = await client.post(REFRESH_URL, json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 401


async def test_access_token_cannot_be_used_as_refresh(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    tokens = (await _login(client, "20230001")).json()
    response = await client.post(REFRESH_URL, json={"refresh_token": tokens["access_token"]})
    assert response.status_code == 401

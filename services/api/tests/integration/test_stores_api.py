from __future__ import annotations

from datetime import UTC, datetime

from httpx import AsyncClient

from tests.conftest import STUDENT_PASSWORD


async def _auth(client: AsyncClient, account: str = "20230001") -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/login", json={"account": account, "password": STUDENT_PASSWORD}
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def test_list_stores_by_building_orders_by_distance(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    headers = await _auth(client)
    response = await client.get(
        "/api/v1/stores", params={"building_id": seed["building_id"]}, headers=headers
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["distance_m"] == 120


async def test_store_detail_lists_services(client: AsyncClient, seed: dict[str, int]) -> None:
    headers = await _auth(client)
    response = await client.get(f"/api/v1/stores/{seed['store_id']}", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "一号洗衣房"
    assert {service["unit_type"] for service in body["services"]} == {"PIECE", "BUCKET"}


async def test_slots_show_remaining_capacity(client: AsyncClient, seed: dict[str, int]) -> None:
    headers = await _auth(client)
    today = datetime.now(UTC).date().isoformat()
    response = await client.get(
        f"/api/v1/stores/{seed['store_id']}/slots",
        params={"date": today, "leg": "PICKUP"},
        headers=headers,
    )
    assert response.status_code == 200
    slots = response.json()
    assert len(slots) == 2
    assert slots[0]["remaining"] == slots[0]["capacity"] - slots[0]["used"]


async def test_unknown_store_returns_404(client: AsyncClient, seed: dict[str, int]) -> None:
    headers = await _auth(client)
    response = await client.get("/api/v1/stores/9999", headers=headers)
    assert response.status_code == 404

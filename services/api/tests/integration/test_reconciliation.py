from __future__ import annotations

from datetime import UTC, datetime

from httpx import AsyncClient
from sqlalchemy import update

from app.models.catalog import SlotCapacity
from app.services.reconciliation import ReconciliationService
from tests.conftest import STUDENT_PASSWORD

ORDERS_URL = "/api/v1/orders"


async def _auth(client: AsyncClient, account: str) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/login", json={"account": account, "password": STUDENT_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _create_order(client: AsyncClient, headers: dict[str, str], seed: dict[str, int]) -> dict:
    quote = (
        await client.post(
            f"{ORDERS_URL}/quote",
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "DOOR_PICKUP",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
            },
            headers=headers,
        )
    ).json()
    return (
        await client.post(
            ORDERS_URL,
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "DOOR_PICKUP",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
                "pickup_slot_id": seed["pickup_slot_id"],
                "quote_token": quote["quote_token"],
            },
            headers={**headers, "Idempotency-Key": f"recon-{datetime.now(UTC).timestamp()}"},
        )
    ).json()


async def test_reconciliation_is_clean_after_order(
    client: AsyncClient, seed: dict[str, int], session_factory
) -> None:
    student = await _auth(client, "20230001")
    await _create_order(client, student, seed)

    async with session_factory() as session:
        report = await ReconciliationService(session).run()

    assert report.ok, report.as_dict()
    assert report.checked >= 1


async def test_reconciliation_detects_capacity_drift(
    client: AsyncClient, seed: dict[str, int], session_factory
) -> None:
    student = await _auth(client, "20230001")
    await _create_order(client, student, seed)

    async with session_factory() as session:
        await session.execute(
            update(SlotCapacity).where(SlotCapacity.id == seed["pickup_slot_id"]).values(used=3)
        )
        await session.commit()

    async with session_factory() as session:
        report = await ReconciliationService(session).run()

    assert not report.ok
    assert report.mismatches[0].slot_id == seed["pickup_slot_id"]
    assert report.mismatches[0].used == 3
    assert report.mismatches[0].order_count == 1

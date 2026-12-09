from __future__ import annotations

from datetime import UTC, datetime

from httpx import AsyncClient

from tests.conftest import STUDENT_PASSWORD

ADMIN = "/api/v1/admin"
ORDERS_URL = "/api/v1/orders"
STAFF_BASE = "/api/v1/staff"


async def _auth(client: AsyncClient, account: str) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/login", json={"account": account, "password": STUDENT_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _today() -> str:
    return datetime.now(UTC).date().isoformat()


async def test_admin_can_create_store(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    response = await client.post(
        f"{ADMIN}/stores",
        json={
            "name": "三号洗衣房",
            "address": "宿舍区 3 号楼",
            "pickup_fee_cents": 400,
            "return_fee_cents": 300,
        },
        headers=admin,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "三号洗衣房"
    assert body["status"] == "ACTIVE"

    listed = await client.get(f"{ADMIN}/stores", headers=admin)
    assert len(listed.json()) == 3


async def test_staff_and_student_cannot_use_admin_api(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    staff = await _auth(client, "staff01")
    student = await _auth(client, "20230001")

    assert (await client.get(f"{ADMIN}/stores", headers=staff)).status_code == 403
    assert (await client.get(f"{ADMIN}/stores", headers=student)).status_code == 403


async def test_admin_manages_services(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    created = await client.post(
        f"{ADMIN}/stores/{seed['store_id']}/services",
        json={
            "category": "SHOES",
            "name": "运动鞋清洗",
            "unit_type": "PIECE",
            "price_cents": 1500,
        },
        headers=admin,
    )
    assert created.status_code == 201
    service_id = created.json()["id"]

    updated = await client.patch(
        f"{ADMIN}/services/{service_id}",
        json={"price_cents": 1800},
        headers=admin,
    )
    assert updated.status_code == 200
    assert updated.json()["price_cents"] == 1800

    listed = await client.get(f"{ADMIN}/stores/{seed['store_id']}/services", headers=admin)
    assert len(listed.json()) == 3


async def test_slot_upsert_updates_capacity(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    payload = {
        "slot_date": _today(),
        "start_time": "11:00",
        "leg_type": "PICKUP",
        "capacity": 3,
    }
    first = await client.put(
        f"{ADMIN}/stores/{seed['store_id']}/slots", json=payload, headers=admin
    )
    assert first.status_code == 200
    assert first.json()["capacity"] == 3

    second = await client.put(
        f"{ADMIN}/stores/{seed['store_id']}/slots",
        json={**payload, "capacity": 5},
        headers=admin,
    )
    assert second.status_code == 200
    assert second.json()["capacity"] == 5
    assert second.json()["id"] == first.json()["id"]


async def test_capacity_cannot_drop_below_used(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    student = await _auth(client, "20230001")

    slot = await client.put(
        f"{ADMIN}/stores/{seed['store_id']}/slots",
        json={
            "slot_date": _today(),
            "start_time": "11:30",
            "leg_type": "PICKUP",
            "capacity": 2,
        },
        headers=admin,
    )
    slot_id = slot.json()["id"]

    quote = (
        await client.post(
            f"{ORDERS_URL}/quote",
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "DOOR_PICKUP",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
            },
            headers=student,
        )
    ).json()
    created = await client.post(
        ORDERS_URL,
        json={
            "store_id": seed["store_id"],
            "delivery_mode": "DOOR_PICKUP",
            "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
            "pickup_slot_id": slot_id,
            "quote_token": quote["quote_token"],
        },
        headers={**student, "Idempotency-Key": "admin-slot-test"},
    )
    assert created.status_code == 201

    rejected = await client.put(
        f"{ADMIN}/stores/{seed['store_id']}/slots",
        json={
            "slot_date": _today(),
            "start_time": "11:30",
            "leg_type": "PICKUP",
            "capacity": 0,
        },
        headers=admin,
    )
    assert rejected.status_code == 400


async def test_pickup_batch_groups_by_building(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")

    quote = (
        await client.post(
            f"{ORDERS_URL}/quote",
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "DOOR_BOTH",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
            },
            headers=student,
        )
    ).json()
    order = (
        await client.post(
            ORDERS_URL,
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "DOOR_BOTH",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
                "pickup_slot_id": seed["pickup_slot_id"],
                "quote_token": quote["quote_token"],
            },
            headers={**student, "Idempotency-Key": "batch-building-test"},
        )
    ).json()
    await client.post(f"{ORDERS_URL}/{order['order_no']}/pay", headers=student)

    batches = (
        await client.get(f"{STAFF_BASE}/pickup-batches", params={"date": _today()}, headers=staff)
    ).json()
    orders = batches["batches"][0]["orders"]
    assert orders[0]["building_name"] == "1 号楼"


async def test_admin_store_updates_and_listing(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    stores = (await client.get(f"{ADMIN}/stores", headers=admin)).json()
    assert any(store["id"] == seed["store_id"] for store in stores)

    updated = await client.patch(
        f"{ADMIN}/stores/{seed['store_id']}",
        json={"name": "一号洗衣房（新）", "status": "PAUSED"},
        headers=admin,
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "一号洗衣房（新）"

    restored = await client.patch(
        f"{ADMIN}/stores/{seed['store_id']}",
        json={"status": "ACTIVE"},
        headers=admin,
    )
    assert restored.json()["status"] == "ACTIVE"

    services = (
        await client.get(f"{ADMIN}/stores/{seed['store_id']}/services", headers=admin)
    ).json()
    assert len(services) >= 2

    slot = await client.put(
        f"{ADMIN}/stores/{seed['store_id']}/slots",
        json={"slot_date": _today(), "start_time": "10:00:00", "leg_type": "PICKUP", "capacity": 8},
        headers=admin,
    )
    assert slot.status_code == 200
    assert slot.json()["capacity"] == 8

    listed = (
        await client.get(
            f"{ADMIN}/stores/{seed['store_id']}/slots",
            params={"date": _today()},
            headers=admin,
        )
    ).json()
    assert any(row["capacity"] == 8 for row in listed)

    missing = await client.patch(f"{ADMIN}/stores/99999", json={"name": "x"}, headers=admin)
    assert missing.status_code == 404

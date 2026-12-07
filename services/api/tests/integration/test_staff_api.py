from __future__ import annotations

from datetime import UTC, datetime

from httpx import AsyncClient

from tests.conftest import STUDENT_PASSWORD

STAFF_BASE = "/api/v1/staff"
ORDERS_URL = "/api/v1/orders"


async def _auth(client: AsyncClient, account: str) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/login", json={"account": account, "password": STUDENT_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _create_paid_order(
    client: AsyncClient,
    headers: dict[str, str],
    seed: dict[str, int],
    *,
    slot_id: int | None = None,
    mode: str = "DOOR_BOTH",
) -> str:
    quote = (
        await client.post(
            f"{ORDERS_URL}/quote",
            json={
                "store_id": seed["store_id"],
                "delivery_mode": mode,
                "items": [{"service_id": seed["tshirt_id"], "quantity": 2}],
            },
            headers=headers,
        )
    ).json()
    order = (
        await client.post(
            ORDERS_URL,
            json={
                "store_id": seed["store_id"],
                "delivery_mode": mode,
                "items": [{"service_id": seed["tshirt_id"], "quantity": 2}],
                "pickup_slot_id": slot_id,
                "quote_token": quote["quote_token"],
            },
            headers=headers,
        )
    ).json()
    await client.post(f"{ORDERS_URL}/{order['order_no']}/pay", headers=headers)
    return order["order_no"]


async def _staff_action(client: AsyncClient, headers, order_no: str, action: str):
    return await client.post(f"{STAFF_BASE}/orders/{order_no}/{action}", headers=headers)


async def test_staff_full_fulfillment_flow(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    order_no = await _create_paid_order(client, student, seed, slot_id=seed["pickup_slot_id"])

    steps = [
        ("accept", "ACCEPTED"),
        ("pickup", "PICKING"),
        ("picked", "PICKED"),
        ("ready", "READY"),
        ("deliver", "DELIVERING"),
        ("complete", "COMPLETED"),
    ]
    for action, expected in steps:
        response = await _staff_action(client, staff, order_no, action)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == expected


async def test_student_cannot_call_staff_api(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    order_no = await _create_paid_order(client, student, seed)
    response = await _staff_action(client, student, order_no, "accept")
    assert response.status_code == 403


async def test_staff_cannot_touch_other_store_order(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    staff2 = await _auth(client, "staff02")
    order_no = await _create_paid_order(client, student, seed)

    response = await _staff_action(client, staff2, order_no, "accept")
    assert response.status_code == 403
    assert response.json()["code"] == 40302


async def test_reject_moves_order_to_refunding(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    order_no = await _create_paid_order(client, student, seed)

    response = await client.post(
        f"{STAFF_BASE}/orders/{order_no}/reject",
        json={"reason": "今日已约满"},
        headers=staff,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "REFUNDING"


async def test_pickup_batches_group_by_slot(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    await _create_paid_order(client, student, seed, slot_id=seed["pickup_slot_id"])

    today = datetime.now(UTC).date().isoformat()
    response = await client.get(
        f"{STAFF_BASE}/pickup-batches", params={"date": today}, headers=staff
    )
    assert response.status_code == 200
    body = response.json()
    assert body["date"] == today
    assert len(body["batches"]) == 1
    batch = body["batches"][0]
    assert batch["slot_id"] == seed["pickup_slot_id"]
    assert batch["order_count"] == 1


async def test_pickup_batch_orders_by_building_distance(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    near = await _auth(client, "20230001")
    far = await _auth(client, "20230002")
    staff = await _auth(client, "staff01")

    await _create_paid_order(client, far, seed, slot_id=seed["pickup_slot_id"])
    await _create_paid_order(client, near, seed, slot_id=seed["pickup_slot_id"])

    today = datetime.now(UTC).date().isoformat()
    body = (
        await client.get(f"{STAFF_BASE}/pickup-batches", params={"date": today}, headers=staff)
    ).json()
    orders = body["batches"][0]["orders"]
    assert [order["building_name"] for order in orders] == ["1 号楼", "2 号楼"]


async def test_staff_order_list_is_store_scoped(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    staff2 = await _auth(client, "staff02")
    await _create_paid_order(client, student, seed)

    own = await client.get(f"{STAFF_BASE}/orders", headers=staff)
    assert own.status_code == 200
    assert len(own.json()["items"]) == 1

    other = await client.get(f"{STAFF_BASE}/orders", headers=staff2)
    assert other.json()["items"] == []


async def test_exception_and_resume_flow(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    order_no = await _create_paid_order(client, student, seed)

    await _staff_action(client, staff, order_no, "accept")
    await _staff_action(client, staff, order_no, "pickup")

    exception = await client.post(
        f"{STAFF_BASE}/orders/{order_no}/exception",
        json={"reason": "宿舍无人"},
        headers=staff,
    )
    assert exception.status_code == 200
    assert exception.json()["status"] == "EXCEPTION"


async def test_self_service_completes_without_pickup_actions(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    order_no = await _create_paid_order(client, student, seed, mode="SELF")

    # 自送订单没有上门取件，直接到店收衣
    pickup = await _staff_action(client, staff, order_no, "pickup")
    assert pickup.status_code == 409

    for action in ("accept", "receive", "ready", "complete"):
        response = await _staff_action(client, staff, order_no, action)
        assert response.status_code == 200, response.text
    assert response.json()["status"] == "COMPLETED"


async def test_self_drop_with_door_delivery_flow(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    order_no = await _create_paid_order(client, student, seed, mode="DOOR_RETURN")

    pickup = await _staff_action(client, staff, order_no, "pickup")
    assert pickup.status_code == 409

    for action, expected in (
        ("accept", "ACCEPTED"),
        ("receive", "PICKED"),
        ("ready", "READY"),
        ("deliver", "DELIVERING"),
        ("complete", "COMPLETED"),
    ):
        response = await _staff_action(client, staff, order_no, action)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == expected


async def test_door_pickup_order_rejects_dropoff_action(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    order_no = await _create_paid_order(client, student, seed, mode="DOOR_BOTH")

    await _staff_action(client, staff, order_no, "accept")
    response = await _staff_action(client, staff, order_no, "receive")
    assert response.status_code == 409


async def test_door_order_cannot_skip_delivery(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    order_no = await _create_paid_order(client, student, seed, mode="DOOR_BOTH")

    for action in ("accept", "pickup", "picked", "ready"):
        await _staff_action(client, staff, order_no, action)
    response = await _staff_action(client, staff, order_no, "complete")
    assert response.status_code == 409


async def test_invalid_transition_returns_conflict(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    order_no = await _create_paid_order(client, student, seed)

    # 未接单直接取件
    response = await _staff_action(client, staff, order_no, "picked")
    assert response.status_code == 409

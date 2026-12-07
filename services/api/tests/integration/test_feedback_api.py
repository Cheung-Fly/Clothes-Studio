from __future__ import annotations

from datetime import UTC, datetime

from httpx import AsyncClient

from tests.conftest import STUDENT_PASSWORD

BASE = "/api/v1"
ORDERS = f"{BASE}/orders"
STAFF = f"{BASE}/staff"


async def _auth(client: AsyncClient, account: str) -> dict[str, str]:
    response = await client.post(
        f"{BASE}/auth/login",
        json={"account": account, "password": STUDENT_PASSWORD},
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _create_paid_order(
    client: AsyncClient, headers: dict[str, str], seed: dict[str, int]
) -> dict:
    quote = (
        await client.post(
            f"{ORDERS}/quote",
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "DOOR_BOTH",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
            },
            headers=headers,
        )
    ).json()
    order = (
        await client.post(
            ORDERS,
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "DOOR_BOTH",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
                "pickup_slot_id": seed["pickup_slot_id"],
                "quote_token": quote["quote_token"],
            },
            headers={**headers, "Idempotency-Key": f"fb-{datetime.now(UTC).timestamp()}"},
        )
    ).json()
    await client.post(f"{ORDERS}/{order['order_no']}/pay", headers=headers)
    return order


async def _complete_order(
    client: AsyncClient, student: dict[str, str], staff: dict[str, str], seed: dict[str, int]
) -> str:
    order = await _create_paid_order(client, student, seed)
    order_no = order["order_no"]
    for action in ("accept", "pickup", "picked", "ready", "deliver", "complete"):
        response = await client.post(f"{STAFF}/orders/{order_no}/{action}", headers=staff)
        assert response.status_code == 200, response.text
    return order_no


async def test_payment_notifies_student_and_staff(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    await _create_paid_order(client, student, seed)

    student_box = (await client.get(f"{BASE}/notifications", headers=student)).json()
    assert student_box["unread_count"] >= 1
    assert any(item["type"] == "ORDER_STATUS" for item in student_box["items"])

    staff_box = (await client.get(f"{BASE}/notifications", headers=staff)).json()
    assert any(item["type"] == "NEW_ORDER" for item in staff_box["items"])


async def test_mark_read_and_read_all(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    await _create_paid_order(client, student, seed)

    box = (await client.get(f"{BASE}/notifications", headers=student)).json()
    first = box["items"][0]
    marked = await client.post(f"{BASE}/notifications/{first['id']}/read", headers=student)
    assert marked.status_code == 200
    assert marked.json()["read"] is True

    cleared = await client.post(f"{BASE}/notifications/read-all", headers=student)
    assert cleared.status_code == 204
    after = (await client.get(f"{BASE}/notifications", headers=student)).json()
    assert after["unread_count"] == 0


async def test_status_change_creates_notification(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    order = await _create_paid_order(client, student, seed)
    before = (await client.get(f"{BASE}/notifications", headers=student)).json()["unread_count"]

    await client.post(f"{STAFF}/orders/{order['order_no']}/accept", headers=staff)
    after = (await client.get(f"{BASE}/notifications", headers=student)).json()["unread_count"]
    assert after == before + 1


async def test_review_flow(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    order_no = await _complete_order(client, student, staff, seed)

    created = await client.post(
        f"{ORDERS}/{order_no}/review",
        json={"rating": 5, "tags": ["准时", "干净"], "content": "很满意"},
        headers=student,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["rating"] == 5
    assert body["tags"] == ["准时", "干净"]

    order = (await client.get(f"{ORDERS}/{order_no}", headers=student)).json()
    assert order["reviewed"] is True

    again = await client.post(f"{ORDERS}/{order_no}/review", json={"rating": 4}, headers=student)
    assert again.status_code == 409

    store_reviews = (
        await client.get(f"{BASE}/stores/{seed['store_id']}/reviews", headers=student)
    ).json()
    assert store_reviews["average_rating"] == 5.0
    assert len(store_reviews["items"]) == 1

    staff_reviews = (
        await client.get(f"{STAFF}/reviews", params={"rating_max": 3}, headers=staff)
    ).json()
    assert staff_reviews["items"] == []


async def test_review_requires_completed_order(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    order = await _create_paid_order(client, student, seed)

    response = await client.post(
        f"{ORDERS}/{order['order_no']}/review", json={"rating": 5}, headers=student
    )
    assert response.status_code == 409


async def test_review_is_scoped_to_owner(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    other = await _auth(client, "20230002")
    order_no = await _complete_order(client, student, staff, seed)

    response = await client.post(f"{ORDERS}/{order_no}/review", json={"rating": 5}, headers=other)
    assert response.status_code == 403

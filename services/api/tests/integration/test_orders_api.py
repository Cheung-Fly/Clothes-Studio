from __future__ import annotations

from datetime import UTC, datetime

from httpx import AsyncClient

from tests.conftest import STUDENT_PASSWORD

QUOTE_URL = "/api/v1/orders/quote"
ORDERS_URL = "/api/v1/orders"


async def _auth(client: AsyncClient, account: str = "20230001") -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/login", json={"account": account, "password": STUDENT_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _quote(
    client: AsyncClient,
    headers: dict[str, str],
    seed: dict[str, int],
    *,
    quantity: int = 2,
    mode: str = "DOOR_BOTH",
):
    return await client.post(
        QUOTE_URL,
        json={
            "store_id": seed["store_id"],
            "delivery_mode": mode,
            "items": [{"service_id": seed["tshirt_id"], "quantity": quantity}],
        },
        headers=headers,
    )


async def _create(
    client: AsyncClient,
    headers: dict[str, str],
    seed: dict[str, int],
    quote_token: str,
    *,
    slot_id: int | None = None,
    idempotency_key: str | None = None,
):
    extra: dict[str, str] = {}
    if idempotency_key is not None:
        extra["Idempotency-Key"] = idempotency_key
    return await client.post(
        ORDERS_URL,
        json={
            "store_id": seed["store_id"],
            "delivery_mode": "DOOR_BOTH",
            "items": [{"service_id": seed["tshirt_id"], "quantity": 2}],
            "pickup_slot_id": slot_id,
            "quote_token": quote_token,
        },
        headers={**headers, **extra},
    )


async def test_quote_computes_delivery_fee(client: AsyncClient, seed: dict[str, int]) -> None:
    headers = await _auth(client)
    response = await _quote(client, headers, seed)
    assert response.status_code == 200
    body = response.json()
    assert body["subtotal_cents"] == 1000
    assert body["delivery_fee_cents"] == 500
    assert body["total_cents"] == 1500
    assert body["quote_token"]
    assert body["lines"][0]["unit_type"] == "PIECE"


async def test_quote_rejects_unknown_service(client: AsyncClient, seed: dict[str, int]) -> None:
    headers = await _auth(client)
    response = await client.post(
        QUOTE_URL,
        json={
            "store_id": seed["store_id"],
            "delivery_mode": "SELF",
            "items": [{"service_id": 9999, "quantity": 1}],
        },
        headers=headers,
    )
    assert response.status_code == 400


async def test_create_order_reserves_slot(client: AsyncClient, seed: dict[str, int]) -> None:
    headers = await _auth(client)
    quote = (await _quote(client, headers, seed)).json()
    response = await _create(
        client, headers, seed, quote["quote_token"], slot_id=seed["pickup_slot_id"]
    )
    assert response.status_code == 201
    order = response.json()
    assert order["status"] == "CREATED"
    assert order["total_cents"] == 1500

    today = datetime.now(UTC).date().isoformat()
    slots = (
        await client.get(
            f"/api/v1/stores/{seed['store_id']}/slots",
            params={"date": today, "leg": "PICKUP"},
            headers=headers,
        )
    ).json()
    reserved = next(slot for slot in slots if slot["id"] == seed["pickup_slot_id"])
    assert reserved["used"] == 1


async def test_full_slot_returns_409(client: AsyncClient, seed: dict[str, int]) -> None:
    headers = await _auth(client)
    first = (await _quote(client, headers, seed)).json()
    created = await _create(
        client, headers, seed, first["quote_token"], slot_id=seed["tight_slot_id"]
    )
    assert created.status_code == 201

    second = (await _quote(client, headers, seed)).json()
    response = await _create(
        client,
        headers,
        seed,
        second["quote_token"],
        slot_id=seed["tight_slot_id"],
        idempotency_key="another-key",
    )
    assert response.status_code == 409
    assert response.json()["code"] == 40901


async def test_idempotency_key_returns_same_order(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    headers = await _auth(client)
    quote = (await _quote(client, headers, seed)).json()
    first = await _create(client, headers, seed, quote["quote_token"], idempotency_key="key-1")
    second = await _create(client, headers, seed, quote["quote_token"], idempotency_key="key-1")
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["order_no"] == second.json()["order_no"]

    listed = (await client.get(ORDERS_URL, headers=headers)).json()
    assert len(listed["items"]) == 1


async def test_tampered_quote_token_rejected(client: AsyncClient, seed: dict[str, int]) -> None:
    headers = await _auth(client)
    quote = (await _quote(client, headers, seed)).json()
    response = await _create(client, headers, seed, quote["quote_token"] + "x")
    assert response.status_code == 409
    assert response.json()["code"] == 40903


async def test_cancel_releases_slot_and_updates_status(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    headers = await _auth(client)
    quote = (await _quote(client, headers, seed)).json()
    order = (
        await _create(client, headers, seed, quote["quote_token"], slot_id=seed["pickup_slot_id"])
    ).json()

    cancelled = await client.post(f"{ORDERS_URL}/{order['order_no']}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    today = datetime.now(UTC).date().isoformat()
    slots = (
        await client.get(
            f"/api/v1/stores/{seed['store_id']}/slots",
            params={"date": today, "leg": "PICKUP"},
            headers=headers,
        )
    ).json()
    reserved = next(slot for slot in slots if slot["id"] == seed["pickup_slot_id"])
    assert reserved["used"] == 0


async def test_mock_payment_moves_to_paid(client: AsyncClient, seed: dict[str, int]) -> None:
    headers = await _auth(client)
    quote = (await _quote(client, headers, seed, quantity=1, mode="SELF")).json()
    created = await client.post(
        ORDERS_URL,
        json={
            "store_id": seed["store_id"],
            "delivery_mode": "SELF",
            "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
            "quote_token": quote["quote_token"],
        },
        headers=headers,
    )
    order_no = created.json()["order_no"]

    paid = await client.post(f"{ORDERS_URL}/{order_no}/pay", headers=headers)
    assert paid.status_code == 200
    assert paid.json()["status"] == "PAID"
    assert paid.json()["pay_status"] == "PAID"

    again = await client.post(f"{ORDERS_URL}/{order_no}/pay", headers=headers)
    assert again.status_code == 409


async def test_orders_are_scoped_to_owner(client: AsyncClient, seed: dict[str, int]) -> None:
    owner = await _auth(client, "20230001")
    other = await _auth(client, "20230002")

    quote = (await _quote(client, owner, seed, quantity=1, mode="SELF")).json()
    created = await client.post(
        ORDERS_URL,
        json={
            "store_id": seed["store_id"],
            "delivery_mode": "SELF",
            "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
            "quote_token": quote["quote_token"],
        },
        headers=owner,
    )
    order_no = created.json()["order_no"]

    forbidden = await client.get(f"{ORDERS_URL}/{order_no}", headers=other)
    assert forbidden.status_code == 403

    listed = (await client.get(ORDERS_URL, headers=other)).json()
    assert listed["items"] == []


async def test_cancel_after_payment_enters_refunding(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    headers = await _auth(client)
    quote = (await _quote(client, headers, seed, quantity=1, mode="SELF")).json()
    created = await client.post(
        ORDERS_URL,
        json={
            "store_id": seed["store_id"],
            "delivery_mode": "SELF",
            "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
            "quote_token": quote["quote_token"],
        },
        headers=headers,
    )
    order_no = created.json()["order_no"]
    await client.post(f"{ORDERS_URL}/{order_no}/pay", headers=headers)

    cancelled = await client.post(f"{ORDERS_URL}/{order_no}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "REFUNDING"


async def _paid_door_order(
    client: AsyncClient, headers: dict[str, str], seed: dict[str, int]
) -> str:
    quote = (await _quote(client, headers, seed)).json()
    created = await _create(
        client, headers, seed, quote["quote_token"], slot_id=seed["pickup_slot_id"]
    )
    order_no = created.json()["order_no"]
    await client.post(f"{ORDERS_URL}/{order_no}/pay", headers=headers)
    return order_no


async def test_door_photo_upload_and_access(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    other = await _auth(client, "20230002")
    staff = await _auth(client, "staff01")
    order_no = await _paid_door_order(client, student, seed)

    image = ("door.jpg", b"\xff\xd8\xff\xe0" + b"0" * 64, "image/jpeg")
    upload = await client.post(
        f"{ORDERS_URL}/{order_no}/door-photo",
        files={"file": image},
        headers=student,
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    assert body["door_photo"] is True
    assert body["door_marked_at"] is not None

    owner_photo = await client.get(f"{ORDERS_URL}/{order_no}/door-photo", headers=student)
    assert owner_photo.status_code == 200
    assert owner_photo.headers["content-type"].startswith("image/")

    staff_photo = await client.get(f"{ORDERS_URL}/{order_no}/door-photo", headers=staff)
    assert staff_photo.status_code == 200

    forbidden = await client.get(f"{ORDERS_URL}/{order_no}/door-photo", headers=other)
    assert forbidden.status_code == 403


async def test_door_photo_rejected_for_self_drop(client: AsyncClient, seed: dict[str, int]) -> None:
    headers = await _auth(client)
    quote = (await _quote(client, headers, seed, quantity=1, mode="SELF")).json()
    created = await client.post(
        ORDERS_URL,
        json={
            "store_id": seed["store_id"],
            "delivery_mode": "SELF",
            "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
            "quote_token": quote["quote_token"],
        },
        headers=headers,
    )
    order_no = created.json()["order_no"]
    await client.post(f"{ORDERS_URL}/{order_no}/pay", headers=headers)

    image = ("door.jpg", b"\xff\xd8\xff\xe0" + b"0" * 64, "image/jpeg")
    response = await client.post(
        f"{ORDERS_URL}/{order_no}/door-photo",
        files={"file": image},
        headers=headers,
    )
    assert response.status_code == 400


async def test_door_photo_rejected_before_payment(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    headers = await _auth(client)
    quote = (await _quote(client, headers, seed)).json()
    created = await _create(
        client, headers, seed, quote["quote_token"], slot_id=seed["pickup_slot_id"]
    )
    order_no = created.json()["order_no"]

    image = ("door.jpg", b"\xff\xd8\xff\xe0" + b"0" * 64, "image/jpeg")
    response = await client.post(
        f"{ORDERS_URL}/{order_no}/door-photo",
        files={"file": image},
        headers=headers,
    )
    assert response.status_code == 409

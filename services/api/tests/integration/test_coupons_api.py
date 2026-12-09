from __future__ import annotations

from datetime import UTC, datetime

from httpx import AsyncClient

from tests.conftest import STUDENT_PASSWORD

BASE = "/api/v1"
ORDERS = f"{BASE}/orders"


async def _auth(client: AsyncClient, account: str) -> dict[str, str]:
    response = await client.post(
        f"{BASE}/auth/login",
        json={"account": account, "password": STUDENT_PASSWORD},
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _coupon_payload(code: str, value: int = 500, type_: str = "FIXED", min_order: int = 0):
    return {
        "code": code,
        "name": f"测试券 {code}",
        "type": type_,
        "value": value,
        "min_order_cents": min_order,
        "valid_from": "2020-01-01T00:00:00Z",
        "valid_to": "2030-01-01T00:00:00Z",
    }


async def _create_coupon(client: AsyncClient, admin: dict[str, str], **kwargs) -> str:
    payload = _coupon_payload(**kwargs)
    response = await client.post(f"{BASE}/admin/coupons", json=payload, headers=admin)
    assert response.status_code == 201, response.text
    return payload["code"]


async def _quote(
    client: AsyncClient,
    headers: dict[str, str],
    seed: dict[str, int],
    coupon_code: str | None = None,
    quantity: int = 2,
):
    body = {
        "store_id": seed["store_id"],
        "delivery_mode": "DOOR_BOTH",
        "items": [{"service_id": seed["tshirt_id"], "quantity": quantity}],
    }
    if coupon_code:
        body["coupon_code"] = coupon_code
    return await client.post(f"{ORDERS}/quote", json=body, headers=headers)


async def _order(
    client: AsyncClient,
    headers: dict[str, str],
    seed: dict[str, int],
    token: str,
    coupon_code: str | None = None,
):
    body = {
        "store_id": seed["store_id"],
        "delivery_mode": "DOOR_BOTH",
        "items": [{"service_id": seed["tshirt_id"], "quantity": 2}],
        "pickup_slot_id": seed["pickup_slot_id"],
        "quote_token": token,
        "coupon_code": coupon_code,
    }
    return await client.post(
        ORDERS,
        json=body,
        headers={**headers, "Idempotency-Key": f"cp-{datetime.now(UTC).timestamp()}"},
    )


async def test_admin_creates_and_lists_coupon(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    code = await _create_coupon(client, admin, code="save5")

    listed = (await client.get(f"{BASE}/admin/coupons", headers=admin)).json()
    assert any(item["code"] == "SAVE5" for item in listed)
    assert code == "save5"


async def test_staff_cannot_manage_coupons(client: AsyncClient, seed: dict[str, int]) -> None:
    staff = await _auth(client, "staff01")
    response = await client.get(f"{BASE}/admin/coupons", headers=staff)
    assert response.status_code == 403


async def test_quote_applies_fixed_coupon(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    student = await _auth(client, "20230001")
    await _create_coupon(client, admin, code="FIX500")

    quote = (await _quote(client, student, seed, "FIX500")).json()
    assert quote["subtotal_cents"] == 1000
    assert quote["delivery_fee_cents"] == 500
    assert quote["discount_cents"] == 500
    assert quote["total_cents"] == 1000
    assert quote["coupon_code"] == "FIX500"


async def test_quote_applies_percent_coupon(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    student = await _auth(client, "20230001")
    await _create_coupon(client, admin, code="P10", value=10, type_="PERCENT")

    quote = (await _quote(client, student, seed, "P10")).json()
    assert quote["discount_cents"] == 100
    assert quote["total_cents"] == 1400


async def test_coupon_min_order_enforced(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    student = await _auth(client, "20230001")
    await _create_coupon(client, admin, code="BIG", min_order=2000)

    response = await _quote(client, student, seed, "BIG")
    assert response.status_code == 400


async def test_coupon_can_be_used_once(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    student = await _auth(client, "20230001")
    await _create_coupon(client, admin, code="ONCE")

    quote = (await _quote(client, student, seed, "ONCE")).json()
    created = await _order(client, student, seed, quote["quote_token"], "ONCE")
    assert created.status_code == 201, created.text
    order = created.json()
    assert order["discount_cents"] == 500
    assert order["total_cents"] == 1000

    second_quote = await _quote(client, student, seed, "ONCE")
    assert second_quote.status_code == 400


async def test_cancel_releases_coupon(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    student = await _auth(client, "20230001")
    await _create_coupon(client, admin, code="RETRY")

    quote = (await _quote(client, student, seed, "RETRY")).json()
    order = (await _order(client, student, seed, quote["quote_token"], "RETRY")).json()
    cancelled = await client.post(f"{ORDERS}/{order['order_no']}/cancel", headers=student)
    assert cancelled.status_code == 200

    again = await _quote(client, student, seed, "RETRY")
    assert again.status_code == 200
    assert again.json()["discount_cents"] == 500


async def test_payment_record_created_on_pay(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    quote = (await _quote(client, student, seed)).json()
    order = (await _order(client, student, seed, quote["quote_token"])).json()
    order_no = order["order_no"]

    await client.post(f"{ORDERS}/{order_no}/pay", headers=student)
    payments = (await client.get(f"{ORDERS}/{order_no}/payments", headers=student)).json()
    assert len(payments) == 1
    assert payments[0]["channel"] == "MOCK"
    assert payments[0]["amount_cents"] == order["total_cents"]
    assert payments[0]["status"] == "PAID"


async def test_invalid_coupons_rejected(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    student = await _auth(client, "20230001")

    unknown = await _quote(client, student, seed, "NO_SUCH")
    assert unknown.status_code == 400

    expired_payload = _coupon_payload("EXPIRED")
    expired_payload["valid_from"] = "2020-01-01T00:00:00Z"
    expired_payload["valid_to"] = "2021-01-01T00:00:00Z"
    created = await client.post(f"{BASE}/admin/coupons", json=expired_payload, headers=admin)
    assert created.status_code == 201
    expired = await _quote(client, student, seed, "EXPIRED")
    assert expired.status_code == 400

    bad_percent = _coupon_payload("P150", value=150, type_="PERCENT")
    response = await client.post(f"{BASE}/admin/coupons", json=bad_percent, headers=admin)
    assert response.status_code == 400

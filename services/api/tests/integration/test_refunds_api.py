from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime

from httpx import AsyncClient

from tests.conftest import STUDENT_PASSWORD, TEST_SETTINGS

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
) -> str:
    quote = (
        await client.post(
            f"{ORDERS}/quote",
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "SELF",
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
                "delivery_mode": "SELF",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
                "quote_token": quote["quote_token"],
            },
            headers={**headers, "Idempotency-Key": f"rf-{datetime.now(UTC).timestamp()}"},
        )
    ).json()
    order_no = order["order_no"]
    await client.post(f"{ORDERS}/{order_no}/pay", headers=headers)
    return order_no


def _signature(trade_no: str, status: str) -> str:
    key = hmac.new(
        TEST_SETTINGS.jwt_secret.encode("utf-8"), b"payment-callback", hashlib.sha256
    ).digest()
    return hmac.new(key, f"{trade_no}:{status}".encode(), hashlib.sha256).hexdigest()


async def test_reject_then_refund_flow(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    admin = await _auth(client, "admin")
    order_no = await _create_paid_order(client, student, seed)

    rejected = await client.post(
        f"{STAFF}/orders/{order_no}/reject",
        json={"reason": "无法上门"},
        headers=staff,
    )
    assert rejected.json()["status"] == "REFUNDING"

    pending = (await client.get(f"{BASE}/admin/refunds/pending", headers=admin)).json()
    assert any(item["order_no"] == order_no for item in pending)

    refund = await client.post(
        f"{BASE}/admin/orders/{order_no}/refund",
        json={"reason": "学生申请退款"},
        headers=admin,
    )
    assert refund.status_code == 200, refund.text
    assert refund.json()["amount_cents"] == 500

    order = (await client.get(f"{ORDERS}/{order_no}", headers=student)).json()
    assert order["status"] == "REFUNDED"

    history = (await client.get(f"{BASE}/admin/refunds", headers=admin)).json()
    assert any(item["order_no"] == order_no for item in history)

    student_refunds = (await client.get(f"{ORDERS}/{order_no}/refunds", headers=student)).json()
    assert len(student_refunds) == 1


async def test_refund_requires_refunding_status(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    admin = await _auth(client, "admin")
    order_no = await _create_paid_order(client, student, seed)

    response = await client.post(
        f"{BASE}/admin/orders/{order_no}/refund",
        json={"reason": "尝试退款"},
        headers=admin,
    )
    assert response.status_code == 409


async def test_staff_cannot_refund(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    order_no = await _create_paid_order(client, student, seed)
    await client.post(f"{STAFF}/orders/{order_no}/reject", json={"reason": "拒单"}, headers=staff)

    response = await client.post(
        f"{BASE}/admin/orders/{order_no}/refund",
        json={"reason": "越权"},
        headers=staff,
    )
    assert response.status_code == 403


async def test_payment_callback_marks_paid_and_is_idempotent(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    quote = (
        await client.post(
            f"{ORDERS}/quote",
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "SELF",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
            },
            headers=student,
        )
    ).json()
    order = (
        await client.post(
            ORDERS,
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "SELF",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
                "quote_token": quote["quote_token"],
            },
            headers={**student, "Idempotency-Key": f"cb-{datetime.now(UTC).timestamp()}"},
        )
    ).json()
    order_no = order["order_no"]

    initiated = await client.post(f"{ORDERS}/{order_no}/payments/initiate", headers=student)
    assert initiated.status_code == 200
    trade_no = initiated.json()["trade_no"]

    payload = {
        "trade_no": trade_no,
        "status": "PAID",
        "signature": _signature(trade_no, "PAID"),
    }
    callback = await client.post(f"{BASE}/payments/callback", json=payload)
    assert callback.status_code == 200
    assert callback.json()["duplicate"] is False

    order_after = (await client.get(f"{ORDERS}/{order_no}", headers=student)).json()
    assert order_after["status"] == "PAID"
    assert order_after["pay_status"] == "PAID"

    duplicate = await client.post(f"{BASE}/payments/callback", json=payload)
    assert duplicate.json()["duplicate"] is True


async def test_payment_callback_rejects_bad_signature(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    quote = (
        await client.post(
            f"{ORDERS}/quote",
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "SELF",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
            },
            headers=student,
        )
    ).json()
    order = (
        await client.post(
            ORDERS,
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "SELF",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 1}],
                "quote_token": quote["quote_token"],
            },
            headers={**student, "Idempotency-Key": f"bad-{datetime.now(UTC).timestamp()}"},
        )
    ).json()
    initiated = await client.post(
        f"{ORDERS}/{order['order_no']}/payments/initiate", headers=student
    )
    trade_no = initiated.json()["trade_no"]

    response = await client.post(
        f"{BASE}/payments/callback",
        json={"trade_no": trade_no, "status": "PAID", "signature": "bad-signature"},
    )
    assert response.status_code == 400


async def test_refunds_list_empty_for_new_order(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    order_no = await _create_paid_order(client, student, seed)
    response = await client.get(f"{ORDERS}/{order_no}/refunds", headers=student)
    assert response.status_code == 200
    assert response.json() == []


async def test_refund_missing_order_and_empty_lists(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    admin = await _auth(client, "admin")
    missing = await client.post(
        f"{BASE}/admin/orders/NO_SUCH_ORDER/refund",
        json={"reason": "不存在"},
        headers=admin,
    )
    assert missing.status_code == 404
    assert (await client.get(f"{BASE}/admin/refunds", headers=admin)).json() == []
    assert (await client.get(f"{BASE}/admin/refunds/pending", headers=admin)).json() == []

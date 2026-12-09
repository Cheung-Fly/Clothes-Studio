from __future__ import annotations

from datetime import UTC, datetime, timedelta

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


async def _completed_order(
    client: AsyncClient, student: dict[str, str], staff: dict[str, str], seed: dict[str, int]
) -> str:
    quote = (
        await client.post(
            f"{ORDERS}/quote",
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "DOOR_BOTH",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 2}],
            },
            headers=student,
        )
    ).json()
    order = (
        await client.post(
            ORDERS,
            json={
                "store_id": seed["store_id"],
                "delivery_mode": "DOOR_BOTH",
                "items": [{"service_id": seed["tshirt_id"], "quantity": 2}],
                "pickup_slot_id": seed["pickup_slot_id"],
                "quote_token": quote["quote_token"],
            },
            headers={**student, "Idempotency-Key": f"rp-{datetime.now(UTC).timestamp()}"},
        )
    ).json()
    order_no = order["order_no"]
    await client.post(f"{ORDERS}/{order_no}/pay", headers=student)
    for action in ("accept", "pickup", "picked", "ready", "deliver", "complete"):
        await client.post(f"{STAFF}/orders/{order_no}/{action}", headers=staff)
    return order_no


async def test_report_summary_counts_orders_and_services(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    staff = await _auth(client, "staff01")
    admin = await _auth(client, "admin")
    order_no = await _completed_order(client, student, staff, seed)
    await client.post(f"{ORDERS}/{order_no}/review", json={"rating": 5}, headers=student)

    today = datetime.now(UTC).date().isoformat()
    summary = (
        await client.get(
            f"{BASE}/admin/reports/summary",
            params={"from": today, "to": today},
            headers=admin,
        )
    ).json()

    assert summary["orders_total"] == 1
    assert summary["orders_completed"] == 1
    assert summary["revenue_cents"] == 1500
    assert summary["avg_rating"] == 5.0
    assert summary["top_services"][0]["name"] == "T恤普通洗"
    assert summary["daily"][0]["orders"] == 1


async def test_report_csv_export(client: AsyncClient, seed: dict[str, int]) -> None:
    student = await _auth(client, "20230001")
    admin = await _auth(client, "admin")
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
            headers={**student, "Idempotency-Key": f"csv-{datetime.now(UTC).timestamp()}"},
        )
    ).json()

    response = await client.get(f"{BASE}/admin/reports/orders.csv", headers=admin)
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "订单号" in response.text
    assert order["order_no"] in response.text


async def test_report_rejects_inverted_range(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    today = datetime.now(UTC).date()
    response = await client.get(
        f"{BASE}/admin/reports/summary",
        params={"from": (today + timedelta(days=1)).isoformat(), "to": today.isoformat()},
        headers=admin,
    )
    assert response.status_code == 400


async def test_staff_cannot_read_reports(client: AsyncClient, seed: dict[str, int]) -> None:
    staff = await _auth(client, "staff01")
    response = await client.get(f"{BASE}/admin/reports/summary", headers=staff)
    assert response.status_code == 403


async def test_empty_report_returns_zeroes(client: AsyncClient, seed: dict[str, int]) -> None:
    admin = await _auth(client, "admin")
    today = datetime.now(UTC).date().isoformat()
    summary = (
        await client.get(
            f"{BASE}/admin/reports/summary",
            params={"from": today, "to": today},
            headers=admin,
        )
    ).json()
    assert summary["orders_total"] == 0
    assert summary["revenue_cents"] == 0
    assert summary["avg_rating"] is None
    assert summary["daily"] == []
    assert summary["top_services"] == []

    csv_response = await client.get(f"{BASE}/admin/reports/orders.csv", headers=admin)
    assert csv_response.status_code == 200
    assert "订单号" in csv_response.text

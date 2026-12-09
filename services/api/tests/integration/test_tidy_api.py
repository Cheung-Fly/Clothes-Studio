from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.org import Campus
from tests.conftest import STUDENT_PASSWORD

BASE = "/api/v1"
TIDY = f"{BASE}/tidy"


async def _auth(client: AsyncClient, account: str) -> dict[str, str]:
    response = await client.post(
        f"{BASE}/auth/login",
        json={"account": account, "password": STUDENT_PASSWORD},
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _create_task(
    client: AsyncClient,
    headers: dict[str, str],
    seed: dict[str, int],
    **overrides,
) -> dict:
    payload = {
        "title": "宿舍内务整理",
        "description": "扫地、拖地、整理桌面",
        "requirements": "垃圾带下楼",
        "amount_cents": 3000,
        "building_id": seed["building_id"],
        "room": "101",
    }
    payload.update(overrides)
    response = await client.post(f"{TIDY}/tasks", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def test_campus_search_and_switch(
    client: AsyncClient,
    seed: dict[str, int],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        campus = Campus(code="NEUSOFT_CD", name="成都东软学院")
        session.add(campus)
        await session.commit()
        campus_id = campus.id

    found = (await client.get(f"{BASE}/campuses", params={"q": "东软"})).json()
    assert any(item["name"] == "成都东软学院" for item in found)

    student = await _auth(client, "20230001")
    switched = await client.post(
        f"{BASE}/auth/campus", json={"campus_id": campus_id}, headers=student
    )
    assert switched.status_code == 200
    me = (await client.get(f"{BASE}/auth/me", headers=student)).json()
    assert me["campus_id"] == campus_id

    plaza = (await client.get(f"{TIDY}/plaza", headers=student)).json()
    assert plaza == []


async def test_publish_and_plaza_visibility(client: AsyncClient, seed: dict[str, int]) -> None:
    publisher = await _auth(client, "20230001")
    taker = await _auth(client, "20230002")
    task = await _create_task(client, publisher, seed)
    assert task["status"] == "PUBLISHED"
    assert task["can_accept"] is False

    plaza = (await client.get(f"{TIDY}/plaza", headers=taker)).json()
    assert any(item["task_no"] == task["task_no"] for item in plaza)
    assert all(
        item["task_no"] != task["task_no"]
        for item in (await client.get(f"{TIDY}/plaza", headers=publisher)).json()
    )

    detail = await client.get(f"{TIDY}/tasks/{task['task_no']}", headers=taker)
    assert detail.status_code == 200
    assert detail.json()["can_accept"] is True


async def test_accept_start_submit_confirm_and_chat(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    publisher = await _auth(client, "20230001")
    taker = await _auth(client, "20230002")
    outsider = await _auth(client, "staff01")
    task = await _create_task(client, publisher, seed)
    task_no = task["task_no"]

    own = await client.post(f"{TIDY}/tasks/{task_no}/accept", headers=publisher)
    assert own.status_code == 403

    accepted = await client.post(f"{TIDY}/tasks/{task_no}/accept", headers=taker)
    assert accepted.json()["status"] == "ACCEPTED"
    assert accepted.json()["is_taker"] is True

    conflict = await client.post(f"{TIDY}/tasks/{task_no}/accept", headers=publisher)
    assert conflict.status_code == 409

    started = await client.post(f"{TIDY}/tasks/{task_no}/start", headers=taker)
    assert started.json()["status"] == "IN_PROGRESS"

    message = await client.post(
        f"{TIDY}/tasks/{task_no}/messages",
        json={"content": "你好，几点方便？"},
        headers=publisher,
    )
    assert message.status_code == 201
    bad = await client.post(
        f"{TIDY}/tasks/{task_no}/messages",
        json={"content": "围观"},
        headers=outsider,
    )
    assert bad.status_code == 403

    submitted = await client.post(f"{TIDY}/tasks/{task_no}/submit", headers=taker)
    assert submitted.json()["status"] == "SUBMITTED"
    confirmed = await client.post(f"{TIDY}/tasks/{task_no}/confirm", headers=publisher)
    assert confirmed.json()["status"] == "COMPLETED"

    messages = (await client.get(f"{TIDY}/tasks/{task_no}/messages", headers=taker)).json()
    assert len(messages) == 1
    assert messages[0]["content"] == "你好，几点方便？"


async def test_cancel_only_before_start(client: AsyncClient, seed: dict[str, int]) -> None:
    publisher = await _auth(client, "20230001")
    taker = await _auth(client, "20230002")
    task = await _create_task(client, publisher, seed)
    task_no = task["task_no"]

    cancelled = await client.post(f"{TIDY}/tasks/{task_no}/cancel", headers=publisher)
    assert cancelled.json()["status"] == "CANCELLED"
    again = await client.post(f"{TIDY}/tasks/{task_no}/cancel", headers=publisher)
    assert again.status_code == 409

    task2 = await _create_task(client, publisher, seed)
    await client.post(f"{TIDY}/tasks/{task2['task_no']}/accept", headers=taker)
    await client.post(f"{TIDY}/tasks/{task2['task_no']}/start", headers=taker)
    late = await client.post(f"{TIDY}/tasks/{task2['task_no']}/cancel", headers=publisher)
    assert late.status_code == 409


async def test_merchant_apply_approve_and_take_order(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    applicant = await _auth(client, "20230002")
    admin = await _auth(client, "admin")

    apply = await client.post(
        f"{TIDY}/merchants/apply",
        data={
            "business_name": "洁净家政",
            "contact_name": "王五",
            "contact_phone": "13800002222",
            "license_no": "91510100DEMO",
            "base_price_cents": "2500",
            "description": "专注宿舍内务",
        },
        files={"license": ("license.png", b"fake-png-bytes", "image/png")},
        headers=applicant,
    )
    assert apply.status_code == 201, apply.text
    merchant_id = apply.json()["id"]
    assert apply.json()["status"] == "PENDING"

    pending = (
        await client.get(
            f"{BASE}/admin/tidy/merchants", params={"status": "PENDING"}, headers=admin
        )
    ).json()
    assert any(item["id"] == merchant_id for item in pending)

    approved = await client.post(
        f"{BASE}/admin/tidy/merchants/{merchant_id}/review",
        json={"approve": True, "note": "资质齐全"},
        headers=admin,
    )
    assert approved.json()["status"] == "APPROVED"

    me = (await client.get(f"{BASE}/auth/me", headers=applicant)).json()
    assert me["role"] == "MERCHANT"
    assert me["merchant_status"] == "APPROVED"

    merchants = (await client.get(f"{TIDY}/merchants", headers=student)).json()
    assert any(item["business_name"] == "洁净家政" for item in merchants)

    task = await _create_task(client, student, seed)
    taken = await client.post(f"{TIDY}/tasks/{task['task_no']}/accept", headers=applicant)
    assert taken.json()["status"] == "ACCEPTED"

    direct = await _create_task(
        client, student, seed, title="直选商家", merchant_user_id=seed["student2_id"]
    )
    assert direct["status"] == "ACCEPTED"
    assert direct["source"] == "DIRECT"
    assert direct["taker_user_id"] == seed["student2_id"]


async def test_direct_order_requires_approved_merchant(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    response = await client.post(
        f"{TIDY}/tasks",
        json={
            "title": "直选商家",
            "description": "整理",
            "amount_cents": 2000,
            "merchant_user_id": seed["student2_id"],
        },
        headers=student,
    )
    assert response.status_code == 400


async def test_merchant_review_requires_admin(client: AsyncClient, seed: dict[str, int]) -> None:
    applicant = await _auth(client, "20230002")
    admin = await _auth(client, "admin")
    apply = await client.post(
        f"{TIDY}/merchants/apply",
        data={
            "business_name": "洁净家政",
            "contact_name": "王五",
            "contact_phone": "13800002222",
            "license_no": "91510100DEMO",
            "base_price_cents": "2500",
        },
        files={"license": ("license.png", b"fake-png-bytes", "image/png")},
        headers=applicant,
    )
    merchant_id = apply.json()["id"]
    response = await client.post(
        f"{BASE}/admin/tidy/merchants/{merchant_id}/review",
        json={"approve": True},
        headers=applicant,
    )
    assert response.status_code == 403
    license_file = await client.get(
        f"{BASE}/admin/tidy/merchants/{merchant_id}/license", headers=admin
    )
    assert license_file.status_code == 200
    assert license_file.headers["content-type"].startswith("image/png")

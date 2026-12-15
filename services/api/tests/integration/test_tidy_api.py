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
    buildings = (await client.get(f"{BASE}/campuses/{campus_id}/buildings")).json()
    assert buildings == []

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

    await client.post(f"{TIDY}/tasks/{task_no}/pay", headers=publisher)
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
    await client.post(f"{TIDY}/tasks/{task2['task_no']}/pay", headers=publisher)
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
    assert me["role"] == "STUDENT"
    assert me["merchant_status"] == "APPROVED"

    # 同一账号仍是学生：可以继续发布需求，也能作为商家被直选或接广场单。
    own_task = await _create_task(
        client, applicant, seed, title="商家也能发布需求", amount_cents=1200
    )
    assert own_task["publisher_id"] == seed["student2_id"]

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

    self_order = await client.post(
        f"{TIDY}/tasks",
        json={
            "title": "给自己下单",
            "description": "x",
            "amount_cents": 100,
            "merchant_user_id": seed["student2_id"],
        },
        headers=applicant,
    )
    assert self_order.status_code == 400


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


async def test_my_tasks_and_detail_visibility(client: AsyncClient, seed: dict[str, int]) -> None:
    publisher = await _auth(client, "20230001")
    taker = await _auth(client, "20230002")
    staff = await _auth(client, "staff01")
    task = await _create_task(client, publisher, seed)
    task_no = task["task_no"]

    mine = (await client.get(f"{TIDY}/tasks/mine", headers=publisher)).json()
    assert any(item["task_no"] == task_no for item in mine["published"])

    assert (await client.get(f"{TIDY}/tasks/{task_no}", headers=staff)).status_code == 200
    await client.post(f"{TIDY}/tasks/{task_no}/accept", headers=taker)
    assert (await client.get(f"{TIDY}/tasks/{task_no}", headers=staff)).status_code == 404
    assert (await client.get(f"{TIDY}/tasks/{task_no}", headers=taker)).status_code == 200

    taken = (await client.get(f"{TIDY}/tasks/mine", headers=taker)).json()
    assert any(item["task_no"] == task_no for item in taken["taken"])


async def test_message_requires_taker_and_role_guards(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    publisher = await _auth(client, "20230001")
    taker = await _auth(client, "20230002")
    task = await _create_task(client, publisher, seed)
    task_no = task["task_no"]

    early = await client.post(
        f"{TIDY}/tasks/{task_no}/messages",
        json={"content": "还没人接单"},
        headers=publisher,
    )
    assert early.status_code == 409

    await client.post(f"{TIDY}/tasks/{task_no}/accept", headers=taker)
    assert (
        await client.post(f"{TIDY}/tasks/{task_no}/start", headers=publisher)
    ).status_code == 403
    assert (await client.post(f"{TIDY}/tasks/{task_no}/submit", headers=taker)).status_code == 409
    assert (await client.post(f"{TIDY}/tasks/{task_no}/confirm", headers=taker)).status_code == 403


async def test_plaza_filters(client: AsyncClient, seed: dict[str, int]) -> None:
    publisher = await _auth(client, "20230001")
    viewer = await _auth(client, "20230002")
    await _create_task(client, publisher, seed, title="擦窗户", building_id=seed["building_id"])
    await _create_task(client, publisher, seed, title="整理衣柜", building_id=seed["building2_id"])

    by_keyword = (await client.get(f"{TIDY}/plaza", params={"q": "擦窗"}, headers=viewer)).json()
    assert len(by_keyword) == 1
    by_building = (
        await client.get(
            f"{TIDY}/plaza", params={"building_id": seed["building2_id"]}, headers=viewer
        )
    ).json()
    assert len(by_building) == 1
    assert by_building[0]["title"] == "整理衣柜"


async def test_merchant_reapply_after_reject_and_license(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    applicant = await _auth(client, "20230002")
    admin = await _auth(client, "admin")
    application = {
        "business_name": "洁净家政",
        "contact_name": "王五",
        "contact_phone": "13800002222",
        "license_no": "91510100DEMO",
        "base_price_cents": "2500",
    }
    created = await client.post(
        f"{TIDY}/merchants/apply",
        data=application,
        files={"license": ("license.png", b"fake-png-bytes", "image/png")},
        headers=applicant,
    )
    merchant_id = created.json()["id"]
    rejected = await client.post(
        f"{BASE}/admin/tidy/merchants/{merchant_id}/review",
        json={"approve": False, "note": "执照模糊"},
        headers=admin,
    )
    assert rejected.json()["status"] == "REJECTED"

    again = await client.post(f"{TIDY}/merchants/apply", data=application, headers=applicant)
    assert again.status_code == 201
    assert again.json()["status"] == "PENDING"

    mine = await client.get(f"{TIDY}/merchants/me", headers=applicant)
    assert mine.json()["status"] == "PENDING"
    own_license = await client.get(f"{TIDY}/merchants/me/license", headers=applicant)
    assert own_license.status_code == 200


async def test_tidy_permission_and_validation_edges(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    taker = await _auth(client, "20230002")
    staff = await _auth(client, "staff01")

    assert (
        await client.post(
            f"{TIDY}/tasks",
            json={"title": "员工发单", "description": "x", "amount_cents": 100},
            headers=staff,
        )
    ).status_code == 403
    assert (
        await client.post(
            f"{TIDY}/tasks",
            json={
                "title": "错误楼栋",
                "description": "x",
                "amount_cents": 100,
                "building_id": 99999,
            },
            headers=student,
        )
    ).status_code == 400
    assert (await client.get(f"{TIDY}/plaza", headers=staff)).status_code == 403
    assert (await client.get(f"{TIDY}/merchants/me", headers=student)).status_code == 404
    assert (await client.get(f"{BASE}/admin/tidy/merchants", headers=staff)).status_code == 403
    assert (
        await client.post(
            f"{TIDY}/merchants/apply",
            data={
                "business_name": "员工商家",
                "contact_name": "李四",
                "contact_phone": "13800001111",
                "license_no": "X",
                "base_price_cents": "1000",
            },
            headers=staff,
        )
    ).status_code == 403

    task = await _create_task(client, student, seed)
    task_no = task["task_no"]
    assert (await client.post(f"{TIDY}/tasks/{task_no}/accept", headers=staff)).status_code == 403

    await client.post(f"{TIDY}/tasks/{task_no}/accept", headers=taker)
    assert (await client.post(f"{TIDY}/tasks/{task_no}/cancel", headers=taker)).status_code == 403

    first = await client.post(
        f"{TIDY}/tasks/{task_no}/messages",
        json={"content": "第一条"},
        headers=student,
    )
    await client.post(
        f"{TIDY}/tasks/{task_no}/messages",
        json={"content": "第二条"},
        headers=taker,
    )
    after = (
        await client.get(
            f"{TIDY}/tasks/{task_no}/messages",
            params={"after_id": first.json()["id"]},
            headers=student,
        )
    ).json()
    assert len(after) == 1
    assert after[0]["content"] == "第二条"


async def _approved_merchant(
    client: AsyncClient,
    applicant: dict[str, str],
    admin: dict[str, str],
    business: str = "洁净家政",
) -> int:
    created = await client.post(
        f"{TIDY}/merchants/apply",
        data={
            "business_name": business,
            "contact_name": "王五",
            "contact_phone": "13800002222",
            "license_no": "91510100DEMO",
            "base_price_cents": "3000",
        },
        files={"license": ("license.png", b"fake-png-bytes", "image/png")},
        headers=applicant,
    )
    merchant_id = created.json()["id"]
    approved = await client.post(
        f"{BASE}/admin/tidy/merchants/{merchant_id}/review",
        json={"approve": True},
        headers=admin,
    )
    assert approved.json()["status"] == "APPROVED"
    return created.json()["user_id"]


async def test_tidy_payment_escrow_and_review(client: AsyncClient, seed: dict[str, int]) -> None:
    publisher = await _auth(client, "20230001")
    taker = await _auth(client, "20230002")
    task = await _create_task(client, publisher, seed)
    task_no = task["task_no"]
    assert task["can_pay"] is True

    await client.post(f"{TIDY}/tasks/{task_no}/accept", headers=taker)
    early_start = await client.post(f"{TIDY}/tasks/{task_no}/start", headers=taker)
    assert early_start.status_code == 409

    taker_pay = await client.post(f"{TIDY}/tasks/{task_no}/pay", headers=taker)
    assert taker_pay.status_code == 403

    paid = await client.post(f"{TIDY}/tasks/{task_no}/pay", headers=publisher)
    assert paid.status_code == 200
    assert paid.json()["status"] == "PAID"
    assert paid.json()["amount_cents"] == 3000
    assert (await client.post(f"{TIDY}/tasks/{task_no}/pay", headers=publisher)).status_code == 409

    payment = (await client.get(f"{TIDY}/tasks/{task_no}/payment", headers=taker)).json()
    assert payment["status"] == "PAID"

    assert (await client.post(f"{TIDY}/tasks/{task_no}/start", headers=taker)).json()[
        "status"
    ] == "IN_PROGRESS"
    await client.post(f"{TIDY}/tasks/{task_no}/submit", headers=taker)
    done = await client.post(f"{TIDY}/tasks/{task_no}/confirm", headers=publisher)
    assert done.json()["status"] == "COMPLETED"
    assert done.json()["can_review"] is True

    assert (
        await client.post(f"{TIDY}/tasks/{task_no}/review", json={"rating": 4}, headers=taker)
    ).status_code == 403
    review = await client.post(
        f"{TIDY}/tasks/{task_no}/review",
        json={"rating": 5, "tags": ["准时", "干净"], "content": "很满意"},
        headers=publisher,
    )
    assert review.status_code == 201, review.text
    assert review.json()["rating"] == 5
    assert (
        await client.post(f"{TIDY}/tasks/{task_no}/review", json={"rating": 4}, headers=publisher)
    ).status_code == 409

    fetched = (await client.get(f"{TIDY}/tasks/{task_no}/review", headers=taker)).json()
    assert fetched["rating"] == 5
    detail = (await client.get(f"{TIDY}/tasks/{task_no}", headers=publisher)).json()
    assert detail["reviewed"] is True
    assert detail["settled_at"] is not None


async def test_cancel_refunds_payment(client: AsyncClient, seed: dict[str, int]) -> None:
    publisher = await _auth(client, "20230001")
    task = await _create_task(client, publisher, seed)
    task_no = task["task_no"]
    await client.post(f"{TIDY}/tasks/{task_no}/pay", headers=publisher)

    cancelled = await client.post(f"{TIDY}/tasks/{task_no}/cancel", headers=publisher)
    assert cancelled.json()["status"] == "CANCELLED"

    detail = (await client.get(f"{TIDY}/tasks/{task_no}", headers=publisher)).json()
    assert detail["pay_status"] == "REFUNDED"
    payment = (await client.get(f"{TIDY}/tasks/{task_no}/payment", headers=publisher)).json()
    assert payment["status"] == "REFUNDED"

    again = await client.post(f"{TIDY}/tasks/{task_no}/pay", headers=publisher)
    assert again.status_code == 409


async def test_merchant_services_and_direct_order(
    client: AsyncClient, seed: dict[str, int]
) -> None:
    student = await _auth(client, "20230001")
    applicant = await _auth(client, "20230002")
    admin = await _auth(client, "admin")
    merchant_user_id = await _approved_merchant(client, applicant, admin)

    forbidden = await client.get(f"{TIDY}/merchant/services", headers=student)
    assert forbidden.status_code == 404

    created = await client.post(
        f"{TIDY}/merchant/services",
        json={"name": "深度整理", "description": "衣柜与桌面", "price_cents": 4500},
        headers=applicant,
    )
    assert created.status_code == 201, created.text
    service_id = created.json()["id"]

    own = (await client.get(f"{TIDY}/merchant/services", headers=applicant)).json()
    assert len(own) == 1

    public = (
        await client.get(f"{TIDY}/merchants/{merchant_user_id}/services", headers=student)
    ).json()
    assert public[0]["name"] == "深度整理"

    order = await _create_task(
        client,
        student,
        seed,
        title="套餐直选",
        merchant_user_id=merchant_user_id,
        merchant_service_id=service_id,
    )
    assert order["amount_cents"] == 4500
    assert order["service_name"] == "深度整理"
    assert order["status"] == "ACCEPTED"

    bad = await client.post(
        f"{TIDY}/tasks",
        json={
            "title": "错误套餐",
            "description": "x",
            "amount_cents": 100,
            "merchant_user_id": merchant_user_id,
            "merchant_service_id": 99999,
        },
        headers=student,
    )
    assert bad.status_code == 400

    await client.post(f"{TIDY}/tasks/{order['task_no']}/pay", headers=student)
    await client.post(f"{TIDY}/tasks/{order['task_no']}/start", headers=applicant)
    await client.post(f"{TIDY}/tasks/{order['task_no']}/submit", headers=applicant)
    await client.post(f"{TIDY}/tasks/{order['task_no']}/confirm", headers=student)
    await client.post(
        f"{TIDY}/tasks/{order['task_no']}/review",
        json={"rating": 4, "tags": ["专业"]},
        headers=student,
    )
    merchants = (await client.get(f"{TIDY}/merchants", headers=student)).json()
    row = next(item for item in merchants if item["user_id"] == merchant_user_id)
    assert row["rating_avg"] == 4.0
    assert row["rating_count"] == 1

    updated = await client.patch(
        f"{TIDY}/merchant/services/{service_id}",
        json={"price_cents": 5000, "status": "INACTIVE"},
        headers=applicant,
    )
    assert updated.json()["price_cents"] == 5000
    assert updated.json()["status"] == "INACTIVE"

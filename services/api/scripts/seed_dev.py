"""Seed a local development dataset (idempotent).

Run from services/api after `alembic upgrade head`:

    python scripts/seed_dev.py

Default demo password: Passw0rd!  (change before any shared environment)
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.pii import encrypt_pii, phone_lookup_hash
from app.core.security import hash_password
from app.models import (
    Building,
    Campus,
    MerchantProfile,
    MerchantService,
    ServiceItem,
    SlotCapacity,
    StaffProfile,
    Store,
    StoreBuilding,
    StudentProfile,
    User,
)

DEMO_PASSWORD = "Passw0rd!"
DEMO_PHONE = "13800001234"


async def _get_or_create_campus(session, name: str, code: str) -> Campus:
    campus = (await session.execute(select(Campus).where(Campus.code == code))).scalar_one_or_none()
    if campus is None:
        legacy = (
            await session.execute(select(Campus).where(Campus.code == "MAIN"))
        ).scalar_one_or_none()
        if legacy is not None:
            legacy.code = code
            legacy.name = name
            campus = legacy
        else:
            campus = Campus(code=code, name=name)
            session.add(campus)
            await session.flush()
    elif campus.name != name:
        campus.name = name
    return campus


async def _get_or_create_building(session, campus_id: int, name: str) -> Building:
    building = (
        await session.execute(
            select(Building).where(Building.campus_id == campus_id, Building.name == name)
        )
    ).scalar_one_or_none()
    if building is None:
        building = Building(campus_id=campus_id, name=name)
        session.add(building)
        await session.flush()
    return building


async def _get_or_create_user(session, **kwargs) -> User:
    user = (
        await session.execute(select(User).where(User.login_name == kwargs["login_name"]))
    ).scalar_one_or_none()
    if user is None:
        user = User(**kwargs)
        session.add(user)
        await session.flush()
    return user


async def _get_or_create_service(
    session,
    *,
    store_id: int,
    category: str,
    name: str,
    unit_type: str,
    price_cents: int,
) -> ServiceItem:
    service = (
        await session.execute(
            select(ServiceItem).where(ServiceItem.store_id == store_id, ServiceItem.name == name)
        )
    ).scalar_one_or_none()
    if service is None:
        service = ServiceItem(
            store_id=store_id,
            category=category,
            name=name,
            unit_type=unit_type,
            price_cents=price_cents,
        )
        session.add(service)
        await session.flush()
    return service


async def _get_or_create_slot(
    session,
    *,
    store_id: int,
    slot_date,
    start_time: time,
    leg_type: str,
    capacity: int,
) -> SlotCapacity:
    slot = (
        await session.execute(
            select(SlotCapacity).where(
                SlotCapacity.store_id == store_id,
                SlotCapacity.slot_date == slot_date,
                SlotCapacity.start_time == start_time,
                SlotCapacity.leg_type == leg_type,
            )
        )
    ).scalar_one_or_none()
    if slot is None:
        slot = SlotCapacity(
            store_id=store_id,
            slot_date=slot_date,
            start_time=start_time,
            leg_type=leg_type,
            capacity=capacity,
        )
        session.add(slot)
        await session.flush()
    return slot


async def main() -> None:
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async with factory() as session:
        campus = await _get_or_create_campus(session, "成都东软学院", "NEUSOFT_CD")
        building = await _get_or_create_building(session, campus.id, "1 号楼")
        for dorm in ("学生公寓A栋", "学生公寓B栋", "学生公寓C栋"):
            await _get_or_create_building(session, campus.id, dorm)

        store = (
            await session.execute(
                select(Store).where(Store.campus_id == campus.id, Store.name == "一号洗衣房")
            )
        ).scalar_one_or_none()
        if store is None:
            store = Store(
                campus_id=campus.id,
                name="一号洗衣房",
                address="宿舍区 1 号楼",
                pickup_fee_cents=300,
                return_fee_cents=200,
            )
            session.add(store)
            await session.flush()

        link = (
            await session.execute(
                select(StoreBuilding).where(
                    StoreBuilding.store_id == store.id,
                    StoreBuilding.building_id == building.id,
                )
            )
        ).scalar_one_or_none()
        if link is None:
            session.add(StoreBuilding(store_id=store.id, building_id=building.id, distance_m=120))

        tshirt = await _get_or_create_service(
            session,
            store_id=store.id,
            category="WASH",
            name="T恤普通洗",
            unit_type="PIECE",
            price_cents=500,
        )
        await _get_or_create_service(
            session,
            store_id=store.id,
            category="BUCKET",
            name="标准桶洗",
            unit_type="BUCKET",
            price_cents=1990,
        )

        today = datetime.now(UTC).date()
        await _get_or_create_slot(
            session,
            store_id=store.id,
            slot_date=today,
            start_time=time(10, 0),
            leg_type="PICKUP",
            capacity=5,
        )
        await _get_or_create_slot(
            session,
            store_id=store.id,
            slot_date=today,
            start_time=time(18, 0),
            leg_type="RETURN",
            capacity=5,
        )

        student = await _get_or_create_user(
            session,
            campus_id=campus.id,
            role="STUDENT",
            login_name="20230001",
            password_hash=hash_password(DEMO_PASSWORD),
            display_name="张三",
            phone_enc=encrypt_pii(DEMO_PHONE, key=settings.pii_key),
            phone_hash=phone_lookup_hash(DEMO_PHONE, key=settings.pii_key),
        )
        staff = await _get_or_create_user(
            session,
            campus_id=campus.id,
            role="STAFF",
            login_name="staff01",
            password_hash=hash_password(DEMO_PASSWORD),
            display_name="李四",
        )
        await _get_or_create_user(
            session,
            campus_id=campus.id,
            role="ADMIN",
            login_name="admin",
            password_hash=hash_password(DEMO_PASSWORD),
            display_name="管理员",
        )

        existing_student = (
            await session.execute(
                select(StudentProfile).where(StudentProfile.user_id == student.id)
            )
        ).scalar_one_or_none()
        if existing_student is None:
            session.add(StudentProfile(user_id=student.id, room="101"))

        existing_staff = (
            await session.execute(select(StaffProfile).where(StaffProfile.user_id == staff.id))
        ).scalar_one_or_none()
        if existing_staff is None:
            session.add(StaffProfile(user_id=staff.id, store_id=store.id))

        merchant_user = await _get_or_create_user(
            session,
            campus_id=campus.id,
            role="STUDENT",
            login_name="merchant01",
            password_hash=hash_password(DEMO_PASSWORD),
            display_name="洁净家政",
        )
        if merchant_user.role != "STUDENT":
            merchant_user.role = "STUDENT"
        pending_user = await _get_or_create_user(
            session,
            campus_id=campus.id,
            role="STUDENT",
            login_name="merchant02",
            password_hash=hash_password(DEMO_PASSWORD),
            display_name="阳光整理",
        )

        license_dir = Path(settings.media_root) / "merchants" / "demo"
        license_dir.mkdir(parents=True, exist_ok=True)
        demo_license = license_dir / "license_merchant01.png"
        if not demo_license.exists():
            demo_license.write_bytes(b"\x89PNG\r\n\x1a\n" + b"demo-license")
        license_rel = "merchants/demo/license_merchant01.png"

        for user, business, status in (
            (merchant_user, "洁净家政", "APPROVED"),
            (pending_user, "阳光整理", "PENDING"),
        ):
            profile = (
                await session.execute(
                    select(MerchantProfile).where(MerchantProfile.user_id == user.id)
                )
            ).scalar_one_or_none()
            if profile is None:
                session.add(
                    MerchantProfile(
                        user_id=user.id,
                        campus_id=campus.id,
                        business_name=business,
                        contact_name=user.display_name,
                        contact_phone=DEMO_PHONE,
                        license_no="91510100DEMO",
                        license_path=license_rel,
                        description="宿舍内务整理、收纳与清洁",
                        base_price_cents=3000,
                        status=status,
                    )
                )

        demo_service = (
            await session.execute(
                select(MerchantService).where(
                    MerchantService.merchant_user_id == merchant_user.id,
                    MerchantService.name == "标准整理",
                )
            )
        ).scalar_one_or_none()
        if demo_service is None:
            session.add(
                MerchantService(
                    merchant_user_id=merchant_user.id,
                    name="标准整理",
                    description="桌面、地面与垃圾清理",
                    price_cents=3000,
                )
            )

        await session.commit()

        print("seed ok")
        print(f"  campus={campus.id} building={building.id} store={store.id}")
        print(f"  service: {tshirt.name} ({tshirt.price_cents / 100:.2f} 元/件)")
        print(f"  student=20230001  staff=staff01  admin=admin  password={DEMO_PASSWORD}")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

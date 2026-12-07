"""Seed a local development dataset (idempotent).

Run from services/api after `alembic upgrade head`:

    python scripts/seed_dev.py

Default demo password: Passw0rd!  (change before any shared environment)
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.pii import encrypt_pii, phone_lookup_hash
from app.core.security import hash_password
from app.models import (
    Campus,
    StaffProfile,
    Store,
    StudentProfile,
    User,
)

DEMO_PASSWORD = "Passw0rd!"
DEMO_PHONE = "13800001234"


async def _get_or_create_campus(session, name: str, code: str) -> Campus:
    campus = (await session.execute(select(Campus).where(Campus.code == code))).scalar_one_or_none()
    if campus is None:
        campus = Campus(code=code, name=name)
        session.add(campus)
        await session.flush()
    return campus


async def _get_or_create_user(session, **kwargs) -> User:
    user = (
        await session.execute(select(User).where(User.login_name == kwargs["login_name"]))
    ).scalar_one_or_none()
    if user is None:
        user = User(**kwargs)
        session.add(user)
        await session.flush()
    return user


async def main() -> None:
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async with factory() as session:
        campus = await _get_or_create_campus(session, "主校区", "MAIN")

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

        await session.commit()

        print("seed ok")
        print(f"  campus={campus.id} store={store.id}")
        print(f"  student=20230001  staff=staff01  admin=admin  password={DEMO_PASSWORD}")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

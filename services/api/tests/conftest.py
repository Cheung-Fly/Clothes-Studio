from __future__ import annotations

import shutil
from collections.abc import AsyncIterator
from datetime import UTC, datetime, time

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.db import get_session
from app.core.pii import encrypt_pii, phone_lookup_hash
from app.core.security import hash_password
from app.main import create_app
from app.models.base import Base
from app.models.catalog import ServiceItem, SlotCapacity
from app.models.identity import StaffProfile, StudentProfile, User
from app.models.org import Building, Campus, Store, StoreBuilding

TEST_SETTINGS = Settings(
    env="test",
    jwt_secret="test-secret-" + "a" * 32,
    pii_key="test-pii-key-" + "b" * 32,
    media_root=".test-media",
)


def pytest_sessionfinish(session: object, exitstatus: int) -> None:
    shutil.rmtree(TEST_SETTINGS.media_root, ignore_errors=True)


STUDENT_PASSWORD = "Passw0rd!"
STUDENT_PHONE = "13800001234"


@pytest_asyncio.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def app(session_factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[object]:
    application = create_app(TEST_SETTINGS)

    async def _override() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    application.dependency_overrides[get_session] = _override
    yield application
    application.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client(app: object) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


@pytest_asyncio.fixture
async def seed(session_factory: async_sessionmaker[AsyncSession]) -> dict[str, int]:
    async with session_factory() as session:
        campus = Campus(code="MAIN", name="主校区")
        session.add(campus)
        await session.flush()

        building = Building(campus_id=campus.id, name="1 号楼")
        building2 = Building(campus_id=campus.id, name="2 号楼")
        session.add_all([building, building2])
        await session.flush()

        store = Store(
            campus_id=campus.id,
            name="一号洗衣房",
            address="宿舍区 1 号楼",
            pickup_fee_cents=300,
            return_fee_cents=200,
        )
        store2 = Store(
            campus_id=campus.id,
            name="二号洗衣房",
            address="宿舍区 2 号楼",
            pickup_fee_cents=300,
            return_fee_cents=200,
        )
        session.add_all([store, store2])
        await session.flush()

        session.add(StoreBuilding(store_id=store.id, building_id=building.id, distance_m=120))
        session.add(StoreBuilding(store_id=store.id, building_id=building2.id, distance_m=500))

        tshirt = ServiceItem(
            store_id=store.id,
            category="WASH",
            name="T恤普通洗",
            unit_type="PIECE",
            price_cents=500,
        )
        bucket = ServiceItem(
            store_id=store.id,
            category="BUCKET",
            name="标准桶洗",
            unit_type="BUCKET",
            price_cents=1990,
        )
        session.add_all([tshirt, bucket])
        await session.flush()

        today = datetime.now(UTC).date()
        pickup_slot = SlotCapacity(
            store_id=store.id,
            slot_date=today,
            start_time=time(10, 0),
            leg_type="PICKUP",
            capacity=2,
        )
        tight_slot = SlotCapacity(
            store_id=store.id,
            slot_date=today,
            start_time=time(10, 30),
            leg_type="PICKUP",
            capacity=1,
        )
        return_slot = SlotCapacity(
            store_id=store.id,
            slot_date=today,
            start_time=time(18, 0),
            leg_type="RETURN",
            capacity=5,
        )
        session.add_all([pickup_slot, tight_slot, return_slot])
        await session.flush()

        student = User(
            campus_id=campus.id,
            role="STUDENT",
            login_name="20230001",
            password_hash=hash_password(STUDENT_PASSWORD),
            display_name="张三",
            phone_enc=encrypt_pii(STUDENT_PHONE, key=TEST_SETTINGS.pii_key),
            phone_hash=phone_lookup_hash(STUDENT_PHONE, key=TEST_SETTINGS.pii_key),
        )
        student2 = User(
            campus_id=campus.id,
            role="STUDENT",
            login_name="20230002",
            password_hash=hash_password(STUDENT_PASSWORD),
            display_name="王五",
        )
        staff = User(
            campus_id=campus.id,
            role="STAFF",
            login_name="staff01",
            password_hash=hash_password(STUDENT_PASSWORD),
            display_name="李四",
        )
        staff2 = User(
            campus_id=campus.id,
            role="STAFF",
            login_name="staff02",
            password_hash=hash_password(STUDENT_PASSWORD),
            display_name="赵六",
        )
        admin = User(
            campus_id=campus.id,
            role="ADMIN",
            login_name="admin",
            password_hash=hash_password(STUDENT_PASSWORD),
            display_name="管理员",
        )
        disabled = User(
            campus_id=campus.id,
            role="STUDENT",
            login_name="20230099",
            password_hash=hash_password(STUDENT_PASSWORD),
            display_name="停用账号",
            status="DISABLED",
        )
        session.add_all([student, student2, staff, staff2, admin, disabled])
        await session.flush()

        session.add(StudentProfile(user_id=student.id, building_id=building.id, room="101"))
        session.add(StudentProfile(user_id=student2.id, building_id=building2.id, room="201"))
        session.add(StaffProfile(user_id=staff.id, store_id=store.id))
        session.add(StaffProfile(user_id=staff2.id, store_id=store2.id))
        await session.commit()

        return {
            "campus_id": campus.id,
            "building_id": building.id,
            "building2_id": building2.id,
            "store_id": store.id,
            "store2_id": store2.id,
            "student_id": student.id,
            "student2_id": student2.id,
            "staff_id": staff.id,
            "staff2_id": staff2.id,
            "admin_id": admin.id,
            "disabled_id": disabled.id,
            "tshirt_id": tshirt.id,
            "bucket_id": bucket.id,
            "pickup_slot_id": pickup_slot.id,
            "tight_slot_id": tight_slot.id,
            "return_slot_id": return_slot.id,
        }

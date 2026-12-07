from __future__ import annotations

from collections.abc import AsyncIterator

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
from app.models.identity import StaffProfile, StudentProfile, User
from app.models.org import Campus, Store

TEST_SETTINGS = Settings(
    env="test",
    jwt_secret="test-secret-" + "a" * 32,
    pii_key="test-pii-key-" + "b" * 32,
)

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
async def session_factory(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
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

        store = Store(
            campus_id=campus.id,
            name="一号洗衣房",
            address="宿舍区 1 号楼",
            pickup_fee_cents=300,
            return_fee_cents=200,
        )
        session.add(store)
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
        staff = User(
            campus_id=campus.id,
            role="STAFF",
            login_name="staff01",
            password_hash=hash_password(STUDENT_PASSWORD),
            display_name="李四",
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
        session.add_all([student, staff, admin, disabled])
        await session.flush()

        session.add(StudentProfile(user_id=student.id, room="101"))
        session.add(StaffProfile(user_id=staff.id, store_id=store.id))
        await session.commit()

        return {
            "campus_id": campus.id,
            "store_id": store.id,
            "student_id": student.id,
            "staff_id": staff.id,
            "admin_id": admin.id,
            "disabled_id": disabled.id,
        }

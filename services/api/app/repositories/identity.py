from __future__ import annotations

from datetime import datetime

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pii import phone_lookup_hash
from app.models.identity import RefreshToken, StaffProfile, User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: int) -> User | None:
        return await self._session.get(User, user_id)

    async def find_by_account(self, account: str, *, pii_key: str) -> User | None:
        normalized = account.strip()
        conditions = [User.login_name == normalized]
        if normalized.isdigit():
            conditions.append(User.phone_hash == phone_lookup_hash(normalized, key=pii_key))
        statement = select(User).where(or_(*conditions))
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def get_staff_store_id(self, user_id: int) -> int | None:
        statement = select(StaffProfile.store_id).where(StaffProfile.user_id == user_id)
        return (await self._session.execute(statement)).scalar_one_or_none()


class RefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, token: RefreshToken) -> None:
        self._session.add(token)

    async def get_for_update(self, jti: str) -> RefreshToken | None:
        statement = select(RefreshToken).where(RefreshToken.jti == jti).with_for_update()
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def revoke(self, token: RefreshToken, *, at: datetime, replaced_by: str) -> None:
        token.revoked_at = at
        token.replaced_by_jti = replaced_by

    async def revoke_all_for_user(self, user_id: int, *, at: datetime) -> None:
        statement = (
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=at)
        )
        await self._session.execute(statement)

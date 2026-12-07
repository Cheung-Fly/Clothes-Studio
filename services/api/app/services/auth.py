from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.models.identity import RefreshToken, User
from app.repositories.identity import RefreshTokenRepository, UserRepository


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class TokenPair:
    access_token: str
    refresh_token: str
    expires_in: int


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)
        self._tokens = RefreshTokenRepository(session)

    async def login(self, account: str, password: str) -> TokenPair:
        user = await self._users.find_by_account(account, pii_key=self._settings.pii_key)
        if user is None or not verify_password(password, user.password_hash):
            raise DomainError(ErrorCode.UNAUTHORIZED, "账号或密码错误")
        if user.status != "ACTIVE":
            raise DomainError(ErrorCode.FORBIDDEN, "账号已被禁用")
        pair, _ = await self._issue(user)
        await self._session.commit()
        return pair

    async def refresh(self, refresh_token: str) -> TokenPair:
        payload = decode_token(refresh_token, settings=self._settings, expected_type="refresh")
        jti = payload.get("jti")
        if not isinstance(jti, str):
            raise DomainError(ErrorCode.UNAUTHORIZED, "无效的凭证")

        record = await self._tokens.get_for_update(jti)
        now = datetime.now(UTC)
        if record is None:
            raise DomainError(ErrorCode.UNAUTHORIZED, "登录已失效，请重新登录")
        if record.revoked_at is not None:
            # 重用检测：旧 token 被再次使用，撤销该用户全部会话
            await self._tokens.revoke_all_for_user(record.user_id, at=now)
            await self._session.commit()
            raise DomainError(ErrorCode.UNAUTHORIZED, "凭证已失效，请重新登录")
        if _as_utc(record.expires_at) <= now:
            raise DomainError(ErrorCode.UNAUTHORIZED, "登录已过期，请重新登录")

        user = await self._users.get_by_id(record.user_id)
        if user is None or user.status != "ACTIVE":
            raise DomainError(ErrorCode.FORBIDDEN, "账号不可用")

        pair, new_jti = await self._issue(user)
        await self._tokens.revoke(record, at=now, replaced_by=new_jti)
        await self._session.commit()
        return pair

    async def logout(self, refresh_token: str) -> None:
        try:
            payload = decode_token(refresh_token, settings=self._settings, expected_type="refresh")
        except DomainError:
            return
        jti = payload.get("jti")
        if not isinstance(jti, str):
            return
        record = await self._tokens.get_for_update(jti)
        if record is not None and record.revoked_at is None:
            await self._tokens.revoke(record, at=datetime.now(UTC), replaced_by="")
            await self._session.commit()

    async def _issue(self, user: User) -> tuple[TokenPair, str]:
        store_id = await self._users.get_staff_store_id(user.id)
        jti = str(uuid4())
        access_token = create_access_token(
            str(user.id), role=user.role, store_id=store_id, settings=self._settings
        )
        refresh_token = create_refresh_token(
            str(user.id),
            role=user.role,
            store_id=store_id,
            jti=jti,
            settings=self._settings,
        )
        expires_at = datetime.now(UTC) + timedelta(days=self._settings.refresh_token_days)
        self._tokens.add(RefreshToken(user_id=user.id, jti=jti, expires_at=expires_at))
        pair = TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=self._settings.access_token_minutes * 60,
        )
        return pair, jti

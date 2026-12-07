from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.core.errors import DomainError, ErrorCode
from app.core.security import decode_token
from app.domain.identity import Principal, Role
from app.repositories.identity import UserRepository

_bearer_scheme = HTTPBearer(auto_error=False)

PrincipalDependency = Callable[..., Awaitable[Principal]]


async def get_current_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> Principal:
    if credentials is None:
        raise DomainError(ErrorCode.UNAUTHORIZED, "请先登录")
    payload = decode_token(credentials.credentials, settings=settings)
    user_id = payload.get("sub")
    if not isinstance(user_id, str) or not user_id.isdigit():
        raise DomainError(ErrorCode.UNAUTHORIZED, "无效的凭证")

    user = await UserRepository(session).get_by_id(int(user_id))
    if user is None:
        raise DomainError(ErrorCode.UNAUTHORIZED, "账号不存在")
    if user.status != "ACTIVE":
        raise DomainError(ErrorCode.FORBIDDEN, "账号已被禁用")

    store_id = await UserRepository(session).get_staff_store_id(user.id)
    return Principal(
        user_id=user.id,
        public_id=user.public_id,
        role=Role(user.role),
        campus_id=user.campus_id,
        store_id=store_id,
    )


def require_roles(*roles: Role) -> PrincipalDependency:
    async def dependency(
        principal: Annotated[Principal, Depends(get_current_principal)],
    ) -> Principal:
        if principal.role not in roles:
            raise DomainError(ErrorCode.FORBIDDEN, "无权访问该资源")
        return principal

    return dependency

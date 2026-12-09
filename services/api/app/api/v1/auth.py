from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_principal
from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.core.pii import decrypt_pii, mask_phone
from app.domain.identity import Principal, Role
from app.models.identity import User
from app.models.org import Campus
from app.models.tidy import MerchantProfile
from app.repositories.identity import UserRepository
from app.schemas.auth import (
    LoginRequest,
    MeResponse,
    RefreshRequest,
    TokenResponse,
)
from app.schemas.tidy import CampusOut, CampusSwitchRequest
from app.services.auth import AuthService
from app.services.tidy import TidyService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TokenResponse:
    pair = await AuthService(session, settings).login(payload.account, payload.password)
    return TokenResponse(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        expires_in=pair.expires_in,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    payload: RefreshRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TokenResponse:
    pair = await AuthService(session, settings).refresh(payload.refresh_token)
    return TokenResponse(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        expires_in=pair.expires_in,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: RefreshRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> Response:
    await AuthService(session, settings).logout(payload.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=MeResponse)
async def read_me(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> MeResponse:
    user: User | None = await UserRepository(session).get_by_id(principal.user_id)
    phone_masked: str | None = None
    if user is not None and user.phone_enc is not None:
        phone_masked = mask_phone(decrypt_pii(user.phone_enc, key=settings.pii_key))
    merchant = (
        await session.execute(
            select(MerchantProfile).where(MerchantProfile.user_id == principal.user_id)
        )
    ).scalar_one_or_none()
    campus = await session.get(Campus, principal.campus_id)
    return MeResponse(
        public_id=principal.public_id,
        role=Role(principal.role).value,
        display_name=user.display_name if user is not None else "",
        campus_id=principal.campus_id,
        campus_name=campus.name if campus is not None else None,
        store_id=principal.store_id,
        phone_masked=phone_masked,
        merchant_status=merchant.status if merchant is not None else None,
    )


@router.post("/campus", response_model=CampusOut)
async def switch_campus(
    payload: CampusSwitchRequest,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> CampusOut:
    return await TidyService(session, settings).switch_campus(principal, payload.campus_id)

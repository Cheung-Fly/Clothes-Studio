from __future__ import annotations

import mimetypes
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_principal
from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.domain.identity import Principal
from app.schemas.tidy import MerchantApplyOut, MerchantReviewRequest
from app.services.merchant_license import resolve_media
from app.services.tidy import TidyService

router = APIRouter(prefix="/admin/tidy", tags=["admin-tidy"])


def _merchant_out(service: TidyService, merchant) -> MerchantApplyOut:  # type: ignore[no-untyped-def]
    return service.merchant_out(merchant)


@router.get("/merchants", response_model=list[MerchantApplyOut])
async def list_merchants(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
) -> list[MerchantApplyOut]:
    service = TidyService(session, settings)
    merchants = await service.admin_merchants(principal, status_filter)
    return [_merchant_out(service, merchant) for merchant in merchants]


@router.post("/merchants/{merchant_id}/review", response_model=MerchantApplyOut)
async def review_merchant(
    merchant_id: int,
    payload: MerchantReviewRequest,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> MerchantApplyOut:
    service = TidyService(session, settings)
    merchant = await service.review_merchant(principal, merchant_id, payload.approve, payload.note)
    return _merchant_out(service, merchant)


@router.get("/merchants/{merchant_id}/license")
async def merchant_license(
    merchant_id: int,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> FileResponse:
    service = TidyService(session, settings)
    merchant = await service.admin_merchant(principal, merchant_id)
    path = resolve_media(settings, merchant.license_path)
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(path, media_type=media_type)

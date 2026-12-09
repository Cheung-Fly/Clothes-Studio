from __future__ import annotations

import mimetypes
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_principal
from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Principal, Role
from app.schemas.tidy import (
    MerchantApplyOut,
    MerchantPublicOut,
    MerchantServiceCreate,
    MerchantServiceOut,
    MerchantServiceUpdate,
    TidyMessageCreate,
    TidyMessageOut,
    TidyPaymentOut,
    TidyReviewCreate,
    TidyReviewOut,
    TidyTaskCreate,
    TidyTaskListResponse,
    TidyTaskOut,
)
from app.services.merchant_license import resolve_media
from app.services.tidy import TidyService

router = APIRouter(prefix="/tidy", tags=["tidy"])


@router.get("/merchants", response_model=list[MerchantPublicOut])
async def list_merchants(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> list[MerchantPublicOut]:
    return await TidyService(session, settings).approved_merchants(principal)


@router.get("/merchants/{merchant_user_id}/services", response_model=list[MerchantServiceOut])
async def merchant_services(
    merchant_user_id: int,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> list[MerchantServiceOut]:
    if principal.role not in (Role.STUDENT, Role.MERCHANT, Role.ADMIN):
        raise DomainError(ErrorCode.FORBIDDEN, "无权查看服务套餐")
    return await TidyService(session, settings).merchant_services(merchant_user_id)


@router.get("/merchant/services", response_model=list[MerchantServiceOut])
async def own_services(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> list[MerchantServiceOut]:
    return await TidyService(session, settings).own_services(principal)


@router.post(
    "/merchant/services", response_model=MerchantServiceOut, status_code=status.HTTP_201_CREATED
)
async def create_service(
    payload: MerchantServiceCreate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> MerchantServiceOut:
    return await TidyService(session, settings).create_service(principal, payload)


@router.patch("/merchant/services/{service_id}", response_model=MerchantServiceOut)
async def update_service(
    service_id: int,
    payload: MerchantServiceUpdate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> MerchantServiceOut:
    return await TidyService(session, settings).update_service(principal, service_id, payload)


@router.post(
    "/merchants/apply",
    response_model=MerchantApplyOut,
    status_code=status.HTTP_201_CREATED,
)
async def apply_merchant(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    business_name: Annotated[str, Form(min_length=1, max_length=64)],
    contact_name: Annotated[str, Form(min_length=1, max_length=32)],
    contact_phone: Annotated[str, Form(min_length=1, max_length=32)],
    license_no: Annotated[str, Form(min_length=1, max_length=64)],
    base_price_cents: Annotated[int, Form(ge=0, le=100000)],
    description: Annotated[str | None, Form(max_length=500)] = None,
    license: Annotated[UploadFile | None, File()] = None,
) -> MerchantApplyOut:
    return await TidyService(session, settings).apply_merchant(
        principal,
        business_name=business_name,
        contact_name=contact_name,
        contact_phone=contact_phone,
        license_no=license_no,
        description=description,
        base_price_cents=base_price_cents,
        license_upload=license,
    )


@router.get("/merchants/me", response_model=MerchantApplyOut)
async def my_merchant(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> MerchantApplyOut:
    merchant = await TidyService(session, settings).my_merchant(principal)
    return TidyService(session, settings).merchant_out(merchant)


@router.get("/merchants/me/license")
async def my_license(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> FileResponse:
    merchant = await TidyService(session, settings).my_merchant(principal)
    path = resolve_media(settings, merchant.license_path)
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(path, media_type=media_type)


@router.get("/plaza", response_model=list[TidyTaskOut])
async def plaza(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    building_id: Annotated[int | None, Query(gt=0)] = None,
    q: Annotated[str | None, Query(max_length=64)] = None,
) -> list[TidyTaskOut]:
    return await TidyService(session, settings).plaza(principal, building_id, q)


@router.get("/tasks/mine", response_model=TidyTaskListResponse)
async def my_tasks(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TidyTaskListResponse:
    published, taken = await TidyService(session, settings).mine(principal)
    return TidyTaskListResponse(published=published, taken=taken)


@router.post("/tasks", response_model=TidyTaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TidyTaskCreate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TidyTaskOut:
    return await TidyService(session, settings).create(principal, payload)


@router.get("/tasks/{task_no}", response_model=TidyTaskOut)
async def get_task(
    task_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TidyTaskOut:
    return await TidyService(session, settings).get(principal, task_no)


@router.post("/tasks/{task_no}/accept", response_model=TidyTaskOut)
async def accept_task(
    task_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TidyTaskOut:
    return await TidyService(session, settings).accept(principal, task_no)


@router.get("/tasks/{task_no}/messages", response_model=list[TidyMessageOut])
async def list_messages(
    task_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    after_id: Annotated[int | None, Query(gt=0)] = None,
) -> list[TidyMessageOut]:
    return await TidyService(session, settings).messages(principal, task_no, after_id)


@router.post(
    "/tasks/{task_no}/messages",
    response_model=TidyMessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def send_message(
    task_no: str,
    payload: TidyMessageCreate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TidyMessageOut:
    return await TidyService(session, settings).send_message(principal, task_no, payload.content)


@router.post("/tasks/{task_no}/pay", response_model=TidyPaymentOut)
async def pay_task(
    task_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TidyPaymentOut:
    return await TidyService(session, settings).pay(principal, task_no)


@router.get("/tasks/{task_no}/payment", response_model=TidyPaymentOut | None)
async def task_payment(
    task_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TidyPaymentOut | None:
    return await TidyService(session, settings).payment(principal, task_no)


@router.post(
    "/tasks/{task_no}/review", response_model=TidyReviewOut, status_code=status.HTTP_201_CREATED
)
async def review_task(
    task_no: str,
    payload: TidyReviewCreate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TidyReviewOut:
    return await TidyService(session, settings).review(principal, task_no, payload)


@router.get("/tasks/{task_no}/review", response_model=TidyReviewOut | None)
async def task_review(
    task_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TidyReviewOut | None:
    return await TidyService(session, settings).task_review(principal, task_no)


@router.post("/tasks/{task_no}/{action}", response_model=TidyTaskOut)
async def transition_task(
    task_no: str,
    action: Literal["start", "submit", "confirm", "cancel"],
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TidyTaskOut:
    from app.domain.tidy.status import TidyAction

    return await TidyService(session, settings).transition(
        principal, task_no, TidyAction(action.upper())
    )

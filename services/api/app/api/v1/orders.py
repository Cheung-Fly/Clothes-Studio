from __future__ import annotations

import mimetypes
from typing import Annotated

from fastapi import APIRouter, Depends, File, Header, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_principal
from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Principal, Role
from app.models.refund import Refund
from app.schemas.order import (
    OrderCreateRequest,
    OrderListResponse,
    OrderOut,
    QuoteRequest,
    QuoteResponse,
)
from app.schemas.payment import PaymentOut
from app.schemas.refund import PaymentInitiateOut, RefundOut
from app.schemas.review import ReviewCreate, ReviewOut
from app.services.door_photo import resolve_photo_path, save_door_photo
from app.services.orders import OrderService, to_out
from app.services.payments import PaymentService
from app.services.reviews import ReviewService

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("/quote", response_model=QuoteResponse)
async def quote_order(
    payload: QuoteRequest,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> QuoteResponse:
    return await OrderService(session, settings).quote(principal, payload)


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
async def create_order(
    payload: OrderCreateRequest,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> OrderOut:
    order = await OrderService(session, settings).create(principal, payload, idempotency_key)
    return to_out(order)


@router.get("", response_model=OrderListResponse)
async def list_orders(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    cursor: Annotated[int | None, Query(gt=0)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> OrderListResponse:
    rows, next_cursor = await OrderService(session, settings).list_orders(principal, cursor, limit)
    return OrderListResponse(items=[to_out(order) for order in rows], next_cursor=next_cursor)


@router.get("/{order_no}", response_model=OrderOut)
async def get_order(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    order = await OrderService(session, settings).get(principal, order_no)
    return to_out(order)


@router.post("/{order_no}/cancel", response_model=OrderOut)
async def cancel_order(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    order = await OrderService(session, settings).cancel(principal, order_no)
    return to_out(order)


@router.post("/{order_no}/pay", response_model=OrderOut)
async def pay_order(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    order = await OrderService(session, settings).pay_mock(principal, order_no)
    return to_out(order)


@router.post("/{order_no}/door-photo", response_model=OrderOut)
async def upload_door_photo(
    order_no: str,
    file: Annotated[UploadFile, File()],
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    service = OrderService(session, settings)
    order = await service.ensure_door_markable(principal, order_no)
    relative = await save_door_photo(settings, order.order_no, file)
    order = await service.set_door_photo(principal, order_no, relative)
    return to_out(order)


@router.get("/{order_no}/door-photo")
async def get_door_photo(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> FileResponse:
    order = await OrderService(session, settings).get(principal, order_no)
    if not order.door_photo_path:
        raise DomainError(ErrorCode.NOT_FOUND, "该订单还没有门口照片")
    path = resolve_photo_path(settings, order.door_photo_path)
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(path, media_type=media_type)


@router.post("/{order_no}/review", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
async def create_review(
    order_no: str,
    payload: ReviewCreate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ReviewOut:
    return await ReviewService(session).create(principal, order_no, payload)


@router.get("/{order_no}/payments", response_model=list[PaymentOut])
async def list_order_payments(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> list[PaymentOut]:
    order = await OrderService(session, settings).get(principal, order_no)
    payments = await PaymentService(session).list_for_order(order.id)
    return [
        PaymentOut(
            id=payment.id,
            order_id=payment.order_id,
            channel=payment.channel,
            trade_no=payment.trade_no,
            amount_cents=payment.amount_cents,
            status=payment.status,
            created_at=payment.created_at,
        )
        for payment in payments
    ]


@router.post("/{order_no}/payments/initiate", response_model=PaymentInitiateOut)
async def initiate_payment(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> PaymentInitiateOut:
    if principal.role is not Role.STUDENT:
        raise DomainError(ErrorCode.FORBIDDEN, "仅学生可发起支付")
    order = await OrderService(session, settings).get(principal, order_no)
    if order.pay_status == "PAID":
        raise DomainError(ErrorCode.STATE_CONFLICT, "订单已支付")
    if order.status != "CREATED":
        raise DomainError(ErrorCode.STATE_CONFLICT, "订单状态不可支付")
    payment = PaymentService(session).initiate(order)
    await session.commit()
    return PaymentInitiateOut(
        trade_no=payment.trade_no,
        channel=payment.channel,
        amount_cents=payment.amount_cents,
    )


@router.get("/{order_no}/refunds", response_model=list[RefundOut])
async def list_order_refunds(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> list[RefundOut]:
    order = await OrderService(session, settings).get(principal, order_no)
    statement = select(Refund).where(Refund.order_id == order.id).order_by(Refund.id.desc())
    refunds = (await session.execute(statement)).scalars()
    return [
        RefundOut(
            id=refund.id,
            order_no=refund.order_no,
            amount_cents=refund.amount_cents,
            reason=refund.reason,
            status=refund.status,
            created_at=refund.created_at,
        )
        for refund in refunds
    ]

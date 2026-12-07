from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_principal, require_roles
from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.domain.identity import Principal, Role
from app.domain.order.status import OrderAction, OrderStatus
from app.schemas.order import OrderListResponse, OrderOut
from app.schemas.review import ReviewListResponse
from app.schemas.staff import PickupBatchResponse, ReasonRequest
from app.services.orders import to_out
from app.services.reviews import ReviewService
from app.services.staff_orders import StaffOrderService

router = APIRouter(
    prefix="/staff",
    tags=["staff"],
    dependencies=[Depends(require_roles(Role.STAFF))],
)


def _service(session: AsyncSession, settings: Settings) -> StaffOrderService:
    return StaffOrderService(session, settings)


@router.get("/orders", response_model=OrderListResponse)
async def list_store_orders(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    status: Annotated[OrderStatus | None, Query()] = None,
    cursor: Annotated[int | None, Query(gt=0)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> OrderListResponse:
    rows, next_cursor = await _service(session, settings).list_orders(
        principal, status=status, cursor=cursor, limit=limit
    )
    return OrderListResponse(items=[to_out(order) for order in rows], next_cursor=next_cursor)


@router.get("/pickup-batches", response_model=PickupBatchResponse)
async def pickup_batches(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    slot_date: Annotated[date | None, Query(alias="date")] = None,
) -> PickupBatchResponse:
    return await _service(session, settings).pickup_batches(principal, slot_date)


@router.get("/reviews", response_model=ReviewListResponse)
async def list_store_reviews(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    rating_max: Annotated[int, Query(ge=1, le=5)] = 5,
) -> ReviewListResponse:
    items = await ReviewService(session).list_staff_reviews(principal, rating_max)
    return ReviewListResponse(items=items)


async def _run(
    session: AsyncSession,
    settings: Settings,
    principal: Principal,
    order_no: str,
    action: OrderAction,
    remark: str | None = None,
) -> OrderOut:
    order = await _service(session, settings).transition(principal, order_no, action, remark)
    return to_out(order)


@router.post("/orders/{order_no}/accept", response_model=OrderOut)
async def accept_order(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    return await _run(session, settings, principal, order_no, OrderAction.ACCEPT)


@router.post("/orders/{order_no}/reject", response_model=OrderOut)
async def reject_order(
    order_no: str,
    payload: ReasonRequest,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    return await _run(session, settings, principal, order_no, OrderAction.REJECT, payload.reason)


@router.post("/orders/{order_no}/pickup", response_model=OrderOut)
async def start_pickup(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    return await _run(session, settings, principal, order_no, OrderAction.START_PICKUP)


@router.post("/orders/{order_no}/picked", response_model=OrderOut)
async def confirm_pickup(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    return await _run(session, settings, principal, order_no, OrderAction.CONFIRM_PICKUP)


@router.post("/orders/{order_no}/receive", response_model=OrderOut)
async def receive_dropoff(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    """自送订单：学生在营业时间内把衣物送到网点，店员确认收衣。"""
    return await _run(session, settings, principal, order_no, OrderAction.RECEIVE_DROPOFF)


@router.post("/orders/{order_no}/ready", response_model=OrderOut)
async def mark_ready(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    return await _run(session, settings, principal, order_no, OrderAction.MARK_READY)


@router.post("/orders/{order_no}/deliver", response_model=OrderOut)
async def start_delivery(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    return await _run(session, settings, principal, order_no, OrderAction.START_DELIVERY)


@router.post("/orders/{order_no}/complete", response_model=OrderOut)
async def complete_order(
    order_no: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    return await _run(session, settings, principal, order_no, OrderAction.COMPLETE)


@router.post("/orders/{order_no}/exception", response_model=OrderOut)
async def report_exception(
    order_no: str,
    payload: ReasonRequest,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> OrderOut:
    return await _run(
        session,
        settings,
        principal,
        order_no,
        OrderAction.REPORT_EXCEPTION,
        payload.reason,
    )

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_principal
from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.domain.identity import Principal
from app.schemas.order import (
    OrderCreateRequest,
    OrderListResponse,
    OrderOut,
    QuoteRequest,
    QuoteResponse,
)
from app.services.orders import OrderService, to_out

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

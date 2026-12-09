from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Role
from app.domain.order.state_machine import state_machine
from app.domain.order.status import OrderAction, OrderStatus
from app.models.order import Order, OrderStatusLog
from app.models.payment import Payment
from app.schemas.refund import PaymentCallbackIn
from app.services.notifications import notify_order_status, notify_staff_new_order
from app.services.payments import PaymentService, verify_callback

router = APIRouter(prefix="/payments", tags=["payments"])


@router.post("/callback")
async def payment_callback(
    payload: PaymentCallbackIn,
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> dict[str, object]:
    """支付网关回调：验签 + 幂等，重复回调返回 duplicate。"""
    if not verify_callback(payload.trade_no, payload.status, payload.signature, settings):
        raise DomainError(ErrorCode.INVALID_PARAM, "回调签名校验失败")

    service = PaymentService(session)
    payment: Payment | None = await service.get_by_trade_no(payload.trade_no)
    if payment is None:
        raise DomainError(ErrorCode.NOT_FOUND, "支付单不存在")
    if payment.status == "PAID":
        return {"status": "ok", "duplicate": True}

    if payload.status == "FAILED":
        payment.status = "FAILED"
        await session.commit()
        return {"status": "failed", "duplicate": False}

    order = await session.get(Order, payment.order_id)
    if order is None:
        raise DomainError(ErrorCode.NOT_FOUND, "订单不存在")
    if order.status != OrderStatus.CREATED.value:
        raise DomainError(ErrorCode.STATE_CONFLICT, "订单状态不可支付")

    target = state_machine.transition(OrderStatus(order.status), OrderAction.PAY, Role.ADMIN)
    order.status = target.value
    order.pay_status = "PAID"
    payment.status = "PAID"
    session.add(
        OrderStatusLog(
            order_id=order.id,
            from_status=OrderStatus.CREATED.value,
            to_status=target.value,
            operator_id=None,
            remark="支付回调",
        )
    )
    notify_order_status(session, order, target.value)
    await notify_staff_new_order(session, order)
    await session.commit()
    return {"status": "ok", "duplicate": False}

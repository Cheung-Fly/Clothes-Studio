from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Principal, Role
from app.domain.order.state_machine import state_machine
from app.domain.order.status import OrderAction, OrderStatus
from app.models.order import Order, OrderStatusLog
from app.models.refund import Refund
from app.services.notifications import notify_order_status
from app.services.payments import PaymentService


class RefundService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._payments = PaymentService(session)

    async def create(self, principal: Principal, order_no: str, reason: str) -> Refund:
        if principal.role is not Role.ADMIN:
            raise DomainError(ErrorCode.FORBIDDEN, "仅管理员可执行退款")

        statement = select(Order).where(Order.order_no == order_no).with_for_update()
        order = (await self._session.execute(statement)).scalar_one_or_none()
        if order is None:
            raise DomainError(ErrorCode.NOT_FOUND, "订单不存在")
        if order.campus_id != principal.campus_id:
            raise DomainError(ErrorCode.DATA_SCOPE_DENIED, "无权操作该校区订单")
        if order.status != OrderStatus.REFUNDING.value:
            raise DomainError(ErrorCode.STATE_CONFLICT, "仅退款中的订单可退款")

        existing = (
            await self._session.execute(
                select(Refund).where(
                    Refund.order_id == order.id,
                    Refund.status.in_(["PENDING", "SUCCEEDED"]),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise DomainError(ErrorCode.STATE_CONFLICT, "该订单已退款")

        payment = await self._payments.latest_paid(order.id)
        amount = payment.amount_cents if payment is not None else order.total_cents
        self._payments.refund(order)

        target = state_machine.transition(
            OrderStatus(order.status), OrderAction.REFUND_DONE, principal.role
        )
        result = await self._session.execute(
            update(Order)
            .where(Order.id == order.id, Order.status == order.status)
            .values(status=target.value, version=Order.version + 1)
        )
        if getattr(result, "rowcount", 0) == 0:
            raise DomainError(ErrorCode.STATE_CONFLICT, "订单状态已变化，请刷新后重试")

        refund = Refund(
            order_id=order.id,
            order_no=order.order_no,
            payment_id=payment.id if payment is not None else None,
            amount_cents=amount,
            reason=reason,
            status="SUCCEEDED",
            operator_id=principal.user_id,
        )
        self._session.add(refund)
        self._session.add(
            OrderStatusLog(
                order_id=order.id,
                from_status=order.status,
                to_status=target.value,
                operator_id=principal.user_id,
                remark=f"退款：{reason}",
            )
        )
        notify_order_status(self._session, order, target.value)
        await self._session.commit()
        return refund

    async def pending_orders(self, principal: Principal) -> list[Order]:
        statement = (
            select(Order)
            .where(
                Order.campus_id == principal.campus_id,
                Order.status == OrderStatus.REFUNDING.value,
            )
            .order_by(Order.id.desc())
            .limit(100)
        )
        return list((await self._session.execute(statement)).scalars())

    async def list(self, principal: Principal) -> list[Refund]:
        statement = (
            select(Refund)
            .join(Order, Order.id == Refund.order_id)
            .where(Order.campus_id == principal.campus_id)
            .order_by(Refund.id.desc())
            .limit(100)
        )
        return list((await self._session.execute(statement)).scalars())

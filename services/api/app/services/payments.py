from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import Order
from app.models.payment import Payment


@dataclass(frozen=True, slots=True)
class PaymentResult:
    channel: str
    trade_no: str
    amount_cents: int


class MockGateway:
    """Mock 支付网关：真实接入时实现同样的 charge/refund 接口即可替换。"""

    def charge(self, order: Order) -> PaymentResult:
        trade_no = f"MOCK{order.order_no}{uuid4().hex[:6].upper()}"
        return PaymentResult(channel="MOCK", trade_no=trade_no, amount_cents=order.total_cents)


class PaymentService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._gateway = MockGateway()

    def record_paid(self, order: Order) -> Payment:
        result = self._gateway.charge(order)
        payment = Payment(
            order_id=order.id,
            channel=result.channel,
            trade_no=result.trade_no,
            amount_cents=result.amount_cents,
            status="PAID",
        )
        self._session.add(payment)
        return payment

    async def list_for_order(self, order_id: int) -> list[Payment]:
        statement = select(Payment).where(Payment.order_id == order_id).order_by(Payment.id.desc())
        return list((await self._session.execute(statement)).scalars())

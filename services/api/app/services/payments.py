from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode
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

    def refund(self, order: Order) -> str:
        return f"REFUND{order.order_no}{uuid4().hex[:6].upper()}"


def callback_signature(trade_no: str, status: str, settings: Settings) -> str:
    key = hmac.new(
        settings.jwt_secret.encode("utf-8"), b"payment-callback", hashlib.sha256
    ).digest()
    message = f"{trade_no}:{status}".encode()
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def verify_callback(trade_no: str, status: str, signature: str, settings: Settings) -> bool:
    expected = callback_signature(trade_no, status, settings)
    return hmac.compare_digest(signature, expected)


class PaymentService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._gateway = MockGateway()

    def initiate(self, order: Order) -> Payment:
        result = self._gateway.charge(order)
        payment = Payment(
            order_id=order.id,
            channel=result.channel,
            trade_no=result.trade_no,
            amount_cents=result.amount_cents,
            status="PENDING",
        )
        self._session.add(payment)
        return payment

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

    def refund(self, order: Order) -> str:
        return self._gateway.refund(order)

    async def get_by_trade_no(self, trade_no: str) -> Payment | None:
        statement = select(Payment).where(Payment.trade_no == trade_no)
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def latest_paid(self, order_id: int) -> Payment | None:
        statement = (
            select(Payment)
            .where(Payment.order_id == order_id, Payment.status == "PAID")
            .order_by(Payment.id.desc())
            .limit(1)
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def list_for_order(self, order_id: int) -> list[Payment]:
        statement = select(Payment).where(Payment.order_id == order_id).order_by(Payment.id.desc())
        return list((await self._session.execute(statement)).scalars())


def ensure_payable(order: Order) -> None:
    if order.pay_status == "PAID":
        raise DomainError(ErrorCode.STATE_CONFLICT, "订单已支付")

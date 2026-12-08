from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, ErrorCode
from app.domain.pricing.money import Money
from app.models.coupon import Coupon


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _discount_for(coupon: Coupon, subtotal_cents: int) -> int:
    if coupon.type == "PERCENT":
        return subtotal_cents * coupon.value // 100
    return min(coupon.value, subtotal_cents)


class CouponService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def validate(self, code: str, subtotal_cents: int) -> tuple[Coupon, Money]:
        coupon = (
            await self._session.execute(select(Coupon).where(Coupon.code == code.strip().upper()))
        ).scalar_one_or_none()
        if coupon is None:
            raise DomainError(ErrorCode.INVALID_PARAM, "优惠券不存在")
        if coupon.status != "ACTIVE":
            raise DomainError(ErrorCode.INVALID_PARAM, "优惠券已停用")
        if coupon.used_at is not None:
            raise DomainError(ErrorCode.INVALID_PARAM, "优惠券已被使用")

        now = datetime.now(UTC)
        if now < _as_utc(coupon.valid_from) or now > _as_utc(coupon.valid_to):
            raise DomainError(ErrorCode.INVALID_PARAM, "优惠券不在有效期内")
        if subtotal_cents < coupon.min_order_cents:
            raise DomainError(
                ErrorCode.INVALID_PARAM,
                f"订单满 {coupon.min_order_cents / 100:.0f} 元可用",
            )

        discount = _discount_for(coupon, subtotal_cents)
        if discount <= 0:
            raise DomainError(ErrorCode.INVALID_PARAM, "优惠券不产生优惠")
        return coupon, Money(discount)

    async def mark_used(self, coupon_id: int, user_id: int, order_id: int) -> None:
        result = await self._session.execute(
            update(Coupon)
            .where(Coupon.id == coupon_id, Coupon.used_at.is_(None))
            .values(
                used_by_user_id=user_id,
                used_order_id=order_id,
                used_at=datetime.now(UTC),
            )
        )
        if getattr(result, "rowcount", 0) == 0:
            raise DomainError(ErrorCode.STATE_CONFLICT, "优惠券已被使用")

    async def release_for_order(self, order_id: int) -> None:
        await self._session.execute(
            update(Coupon)
            .where(Coupon.used_order_id == order_id)
            .values(used_by_user_id=None, used_order_id=None, used_at=None)
        )

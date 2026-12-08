from __future__ import annotations

import csv
import io
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Principal
from app.domain.order.status import OrderStatus
from app.models.feedback import Review
from app.models.order import Order, OrderItem
from app.schemas.report import DailyPoint, ReportSummary, ServiceStat

RELEASED_STATUSES = {OrderStatus.CANCELLED.value, OrderStatus.REFUNDED.value}


def _start(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


class ReportService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _orders(self, principal: Principal, start: date, end: date) -> list[Order]:
        if end < start:
            raise DomainError(ErrorCode.INVALID_PARAM, "结束日期不能早于开始日期")
        if (end - start).days > 366:
            raise DomainError(ErrorCode.INVALID_PARAM, "统计区间不能超过一年")
        statement = select(Order).where(
            Order.campus_id == principal.campus_id,
            Order.created_at >= _start(start),
            Order.created_at < _start(end) + timedelta(days=1),
        )
        return list((await self._session.execute(statement)).scalars())

    async def summary(self, principal: Principal, start: date, end: date) -> ReportSummary:
        orders = await self._orders(principal, start, end)
        order_ids = [order.id for order in orders]

        revenue = sum(
            order.total_cents
            for order in orders
            if order.pay_status == "PAID" and order.status not in RELEASED_STATUSES
        )
        completed = sum(1 for order in orders if order.status == OrderStatus.COMPLETED.value)
        cancelled = sum(1 for order in orders if order.status == OrderStatus.CANCELLED.value)

        daily: dict[str, tuple[int, int]] = {}
        for order in orders:
            key = order.created_at.date().isoformat()
            current = daily.get(key, (0, 0))
            paid = order.pay_status == "PAID" and order.status not in RELEASED_STATUSES
            daily[key] = (
                current[0] + 1,
                current[1] + (order.total_cents if paid else 0),
            )

        stats: dict[str, list[int]] = {}
        if order_ids:
            items = (
                await self._session.execute(
                    select(OrderItem).where(OrderItem.order_id.in_(order_ids))
                )
            ).scalars()
            for item in items:
                entry = stats.setdefault(item.name, [0, 0])
                entry[0] += item.quantity
                entry[1] += item.unit_price_cents * item.quantity

        avg_rating: float | None = None
        if order_ids:
            value = await self._session.scalar(
                select(func.avg(Review.rating)).where(Review.order_id.in_(order_ids))
            )
            avg_rating = round(float(value), 2) if value is not None else None

        return ReportSummary(
            from_date=start.isoformat(),
            to_date=end.isoformat(),
            orders_total=len(orders),
            orders_completed=completed,
            orders_cancelled=cancelled,
            revenue_cents=revenue,
            avg_rating=avg_rating,
            daily=[
                DailyPoint(date=key, orders=value[0], revenue_cents=value[1])
                for key, value in sorted(daily.items())
            ],
            top_services=[
                ServiceStat(name=name, quantity=value[0], amount_cents=value[1])
                for name, value in sorted(stats.items(), key=lambda item: item[1][1], reverse=True)[
                    :10
                ]
            ],
        )

    async def orders_csv(self, principal: Principal, start: date, end: date) -> str:
        orders = await self._orders(principal, start, end)
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["订单号", "状态", "支付状态", "金额(元)", "下单时间"])
        for order in orders:
            writer.writerow(
                [
                    order.order_no,
                    order.status,
                    order.pay_status,
                    f"{order.total_cents / 100:.2f}",
                    order.created_at.isoformat(),
                ]
            )
        return "\ufeff" + buffer.getvalue()

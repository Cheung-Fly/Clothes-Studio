from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.domain.order.status import OrderStatus
from app.models.catalog import SlotCapacity
from app.models.order import Order

# 取消与已退款不再占用容量；退款中仍占用，直到真正释放
RELEASED_STATUSES = (OrderStatus.CANCELLED.value, OrderStatus.REFUNDED.value)


@dataclass(frozen=True, slots=True)
class SlotMismatch:
    slot_id: int
    store_id: int
    leg_type: str
    used: int
    order_count: int

    def as_dict(self) -> dict[str, int | str]:
        return {
            "slot_id": self.slot_id,
            "store_id": self.store_id,
            "leg_type": self.leg_type,
            "used": self.used,
            "order_count": self.order_count,
        }


@dataclass(slots=True)
class ReconciliationReport:
    checked: int
    mismatches: list[SlotMismatch] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.mismatches

    def as_dict(self) -> dict[str, object]:
        return {
            "checked": self.checked,
            "mismatch_count": len(self.mismatches),
            "ok": self.ok,
            "mismatches": [item.as_dict() for item in self.mismatches],
        }


class ReconciliationService:
    """每日对账：容量计数与有效订单数必须一致。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def run(self, slot_date: date | None = None) -> ReconciliationReport:
        statement = select(SlotCapacity)
        if slot_date is not None:
            statement = statement.where(SlotCapacity.slot_date == slot_date)
        slots = list((await self._session.execute(statement)).scalars())

        pickup_counts = await self._count_by(Order.pickup_slot_id)
        return_counts = await self._count_by(Order.return_slot_id)

        mismatches: list[SlotMismatch] = []
        for slot in slots:
            counts = pickup_counts if slot.leg_type == "PICKUP" else return_counts
            order_count = counts.get(slot.id, 0)
            if order_count != slot.used:
                mismatches.append(
                    SlotMismatch(
                        slot_id=slot.id,
                        store_id=slot.store_id,
                        leg_type=slot.leg_type,
                        used=slot.used,
                        order_count=order_count,
                    )
                )
        return ReconciliationReport(checked=len(slots), mismatches=mismatches)

    async def _count_by(self, column: InstrumentedAttribute[int | None]) -> dict[int, int]:
        statement = (
            select(column, func.count())
            .where(column.is_not(None), Order.status.not_in(RELEASED_STATUSES))
            .group_by(column)
        )
        rows = (await self._session.execute(statement)).all()
        return {row[0]: int(row[1]) for row in rows if row[0] is not None}

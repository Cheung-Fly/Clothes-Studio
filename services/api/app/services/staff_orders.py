from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Principal, Role
from app.domain.order.state_machine import state_machine
from app.domain.order.status import OrderAction, OrderStatus
from app.models.catalog import SlotCapacity
from app.models.order import Order, OrderStatusLog
from app.schemas.staff import PickupBatch, PickupBatchResponse
from app.services.orders import to_out

_ACTIVE_PICKUP_STATUSES = (
    OrderStatus.PAID.value,
    OrderStatus.ACCEPTED.value,
)


class StaffOrderService:
    """员工端履约：所有操作都限定在员工所属网点。"""

    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings

    async def list_orders(
        self,
        principal: Principal,
        *,
        status: OrderStatus | None,
        cursor: int | None,
        limit: int,
    ) -> tuple[list[Order], int | None]:
        statement = select(Order).where(Order.store_id == self._store_scope(principal))
        if status is not None:
            statement = statement.where(Order.status == status.value)
        if cursor is not None:
            statement = statement.where(Order.id < cursor)
        statement = statement.order_by(Order.id.desc()).limit(limit + 1)
        rows = list((await self._session.execute(statement)).scalars())
        next_cursor = rows[limit].id if len(rows) > limit else None
        return rows[:limit], next_cursor

    async def transition(
        self,
        principal: Principal,
        order_no: str,
        action: OrderAction,
        remark: str | None = None,
    ) -> Order:
        order = await self._get_order(principal, order_no, for_update=True)
        target = state_machine.transition(OrderStatus(order.status), action, principal.role)
        result = await self._session.execute(
            update(Order)
            .where(Order.id == order.id, Order.status == order.status)
            .values(status=target.value, version=Order.version + 1)
        )
        if getattr(result, "rowcount", 0) == 0:
            raise DomainError(ErrorCode.STATE_CONFLICT, "订单状态已变化，请刷新后重试")

        self._session.add(
            OrderStatusLog(
                order_id=order.id,
                from_status=order.status,
                to_status=target.value,
                operator_id=principal.user_id,
                remark=remark,
            )
        )
        await self._session.commit()
        order.status = target.value
        return order

    async def pickup_batches(
        self, principal: Principal, slot_date: date | None
    ) -> PickupBatchResponse:
        store_id = self._store_scope(principal)
        target_date = slot_date or datetime.now(UTC).date()
        statement = (
            select(Order, SlotCapacity)
            .join(SlotCapacity, SlotCapacity.id == Order.pickup_slot_id)
            .where(
                Order.store_id == store_id,
                SlotCapacity.slot_date == target_date,
                Order.status.in_(_ACTIVE_PICKUP_STATUSES),
            )
            .order_by(SlotCapacity.start_time, Order.created_at)
        )
        rows = (await self._session.execute(statement)).all()

        grouped: dict[int, PickupBatch] = {}
        for order, slot in rows:
            batch = grouped.get(slot.id)
            if batch is None:
                batch = PickupBatch(
                    slot_id=slot.id,
                    start_time=slot.start_time.strftime("%H:%M"),
                    order_count=0,
                    orders=[],
                )
                grouped[slot.id] = batch
            batch.orders.append(to_out(order))
            batch.order_count = len(batch.orders)

        return PickupBatchResponse(
            date=target_date.isoformat(),
            batches=list(grouped.values()),
        )

    # ---------- internals ----------

    def _store_scope(self, principal: Principal) -> int:
        if principal.store_id is None:
            raise DomainError(ErrorCode.FORBIDDEN, "账号未绑定网点")
        return principal.store_id

    async def _get_order(
        self, principal: Principal, order_no: str, *, for_update: bool = False
    ) -> Order:
        statement = select(Order).where(Order.order_no == order_no)
        if for_update:
            statement = statement.with_for_update()
        order = (await self._session.execute(statement)).scalar_one_or_none()
        if order is None:
            raise DomainError(ErrorCode.NOT_FOUND, "订单不存在")
        if principal.role is Role.STAFF and order.store_id != principal.store_id:
            raise DomainError(ErrorCode.DATA_SCOPE_DENIED, "无权操作他店订单")
        return order

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode
from app.domain.fulfillment import needs_delivery, needs_pickup
from app.domain.identity import Principal, Role
from app.domain.order.state_machine import state_machine
from app.domain.order.status import OrderAction, OrderStatus
from app.domain.pricing.engine import DeliveryMode
from app.models.catalog import SlotCapacity
from app.models.identity import StudentProfile
from app.models.order import Order, OrderStatusLog
from app.models.org import Building, StoreBuilding
from app.schemas.staff import PickupBatch, PickupBatchResponse
from app.services.notifications import notify_order_status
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
        self._assert_action_allowed(order, action)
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
        notify_order_status(self._session, order, target.value)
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

        profile_by_user: dict[int, StudentProfile] = {}
        building_names: dict[int, str] = {}
        distance_by_building: dict[int, int] = {}
        if rows:
            user_ids = {order.user_id for order, _ in rows}
            profiles = (
                await self._session.execute(
                    select(StudentProfile).where(StudentProfile.user_id.in_(user_ids))
                )
            ).scalars()
            profile_by_user = {profile.user_id: profile for profile in profiles}
            building_ids = {
                profile.building_id
                for profile in profile_by_user.values()
                if profile.building_id is not None
            }
            if building_ids:
                buildings = (
                    await self._session.execute(
                        select(Building).where(Building.id.in_(building_ids))
                    )
                ).scalars()
                building_names = {building.id: building.name for building in buildings}
                links = (
                    await self._session.execute(
                        select(StoreBuilding).where(
                            StoreBuilding.store_id == store_id,
                            StoreBuilding.building_id.in_(building_ids),
                        )
                    )
                ).scalars()
                distance_by_building = {link.building_id: link.distance_m for link in links}

        route_key: dict[str, tuple[int, str, str]] = {}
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
            item = to_out(order)
            profile = profile_by_user.get(order.user_id)
            building_id = profile.building_id if profile is not None else None
            if profile is not None and building_id is not None:
                item.building_name = building_names.get(building_id)
            distance = (
                distance_by_building.get(building_id, 1_000_000)
                if building_id is not None
                else 1_000_000
            )
            route_key[order.order_no] = (distance, item.building_name or "", order.order_no)
            batch.orders.append(item)
            batch.order_count = len(batch.orders)

        # 路线顺序：先近楼栋、同楼栋按订单号，便于员工少走回头路
        for batch in grouped.values():
            batch.orders.sort(key=lambda item: route_key[item.order_no])

        return PickupBatchResponse(
            date=target_date.isoformat(),
            batches=list(grouped.values()),
        )

    # ---------- internals ----------

    def _assert_action_allowed(self, order: Order, action: OrderAction) -> None:
        """取送方式决定哪些动作有意义：自送不需要上门取件，自取不需要送回。"""
        mode = DeliveryMode(order.delivery_mode)
        if action in (OrderAction.START_PICKUP, OrderAction.CONFIRM_PICKUP) and not needs_pickup(
            mode
        ):
            raise DomainError(ErrorCode.STATE_CONFLICT, "该订单为自送，无需上门取件")
        if action is OrderAction.RECEIVE_DROPOFF and needs_pickup(mode):
            raise DomainError(ErrorCode.STATE_CONFLICT, "该订单需要上门取件，请使用取件流程")
        if action is OrderAction.START_DELIVERY and not needs_delivery(mode):
            raise DomainError(ErrorCode.STATE_CONFLICT, "该订单为自取，无需送回")
        if (
            action is OrderAction.COMPLETE
            and OrderStatus(order.status) is OrderStatus.READY
            and needs_delivery(mode)
        ):
            raise DomainError(ErrorCode.STATE_CONFLICT, "该订单需要送回，请先出发送回")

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

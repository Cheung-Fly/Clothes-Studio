from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode
from app.domain.fulfillment import needs_pickup
from app.domain.identity import Principal, Role
from app.domain.order.state_machine import state_machine
from app.domain.order.status import OrderAction, OrderStatus
from app.domain.pricing.engine import (
    DeliveryMode,
    LineItem,
    Quote,
    StoreFees,
    UnitType,
)
from app.domain.pricing.engine import quote as compute_quote
from app.domain.pricing.money import Money
from app.models.catalog import ServiceItem, SlotCapacity
from app.models.order import Order, OrderItem, OrderStatusLog
from app.models.org import Store
from app.schemas.order import (
    OrderCreateRequest,
    OrderOut,
    QuoteItemIn,
    QuoteLineOut,
    QuoteRequest,
    QuoteResponse,
)
from app.services.coupons import CouponService
from app.services.notifications import notify_order_status, notify_staff_new_order
from app.services.payments import PaymentService
from app.services.quote import QUOTE_TTL_SECONDS, sign_quote, verify_quote


def _order_no() -> str:
    stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    return f"OD{stamp}{uuid4().hex[:6].upper()}"


def to_out(order: Order) -> OrderOut:
    return OrderOut(
        order_no=order.order_no,
        status=order.status,
        delivery_mode=order.delivery_mode,
        store_id=order.store_id,
        subtotal_cents=order.subtotal_cents,
        delivery_fee_cents=order.delivery_fee_cents,
        discount_cents=order.discount_cents,
        total_cents=order.total_cents,
        pay_status=order.pay_status,
        pickup_slot_id=order.pickup_slot_id,
        return_slot_id=order.return_slot_id,
        remark=order.remark,
        created_at=order.created_at,
        door_photo=order.door_photo_path is not None,
        door_marked_at=order.door_marked_at,
        reviewed=order.reviewed_at is not None,
    )


class OrderService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings

    # ---------- quote ----------

    async def quote(self, principal: Principal, request: QuoteRequest) -> QuoteResponse:
        store = await self._get_store(request.store_id, principal)
        services = await self._load_services(request.store_id, request.items)
        _, base = self._price(store, request.items, request.delivery_mode, services)

        discount = Money.zero()
        coupon_code: str | None = None
        if request.coupon_code:
            coupon, discount = await CouponService(self._session).validate(
                request.coupon_code, base.subtotal.cents
            )
            coupon_code = coupon.code

        lines, result = self._price(
            store, request.items, request.delivery_mode, services, discount=discount
        )

        token = sign_quote(
            {
                "u": principal.user_id,
                "s": request.store_id,
                "m": request.delivery_mode.value,
                "i": sorted([[item.service_id, item.quantity] for item in request.items]),
                "t": result.total.cents,
                "c": coupon_code,
            },
            self._settings,
        )
        return QuoteResponse(
            lines=lines,
            subtotal_cents=result.subtotal.cents,
            delivery_fee_cents=result.delivery_fee.cents,
            express_fee_cents=result.express_fee.cents,
            floor_fee_cents=result.floor_fee.cents,
            discount_cents=result.discount.cents,
            total_cents=result.total.cents,
            quote_token=token,
            expires_in=QUOTE_TTL_SECONDS,
            coupon_code=coupon_code,
        )

    # ---------- create ----------

    async def create(
        self,
        principal: Principal,
        request: OrderCreateRequest,
        idempotency_key: str | None,
    ) -> Order:
        if idempotency_key:
            existing = await self._find_by_idempotency(principal.user_id, idempotency_key)
            if existing is not None:
                return existing

        payload = verify_quote(request.quote_token, self._settings)
        self._assert_quote_matches(payload, principal, request)

        store = await self._get_store(request.store_id, principal)
        services = await self._load_services(request.store_id, request.items)
        _, base = self._price(store, request.items, request.delivery_mode, services)

        coupon = None
        discount = Money.zero()
        if request.coupon_code:
            coupon, discount = await CouponService(self._session).validate(
                request.coupon_code, base.subtotal.cents
            )

        _, result = self._price(
            store, request.items, request.delivery_mode, services, discount=discount
        )
        if result.total.cents != payload.get("t"):
            raise DomainError(ErrorCode.QUOTE_EXPIRED, "价格已变化，请重新试算")

        order = Order(
            public_id=str(uuid4()),
            order_no=_order_no(),
            idempotency_key=idempotency_key,
            campus_id=principal.campus_id,
            user_id=principal.user_id,
            store_id=request.store_id,
            status=OrderStatus.CREATED.value,
            delivery_mode=request.delivery_mode.value,
            pickup_slot_id=request.pickup_slot_id,
            return_slot_id=request.return_slot_id,
            subtotal_cents=result.subtotal.cents,
            delivery_fee_cents=result.delivery_fee.cents,
            discount_cents=result.discount.cents,
            total_cents=result.total.cents,
            pay_status="UNPAID",
            remark=request.remark,
        )

        try:
            if request.pickup_slot_id is not None:
                await self._reserve_slot(request.pickup_slot_id, request.store_id, "PICKUP")
            if request.return_slot_id is not None:
                await self._reserve_slot(request.return_slot_id, request.store_id, "RETURN")

            self._session.add(order)
            await self._session.flush()

            for item in request.items:
                service = services[item.service_id]
                self._session.add(
                    OrderItem(
                        order_id=order.id,
                        service_id=service.id,
                        name=service.name,
                        unit_type=service.unit_type,
                        unit_price_cents=service.price_cents,
                        quantity=item.quantity,
                    )
                )
            self._session.add(
                OrderStatusLog(
                    order_id=order.id,
                    from_status=None,
                    to_status=OrderStatus.CREATED.value,
                    operator_id=principal.user_id,
                )
            )
            if coupon is not None:
                await CouponService(self._session).mark_used(coupon.id, principal.user_id, order.id)
            await self._session.commit()
        except IntegrityError as exc:
            await self._session.rollback()
            if idempotency_key:
                existing = await self._find_by_idempotency(principal.user_id, idempotency_key)
                if existing is not None:
                    return existing
            raise DomainError(ErrorCode.STATE_CONFLICT, "订单创建冲突，请重试") from exc
        except DomainError:
            await self._session.rollback()
            raise

        return order

    # ---------- read ----------

    async def list_orders(
        self, principal: Principal, cursor: int | None, limit: int
    ) -> tuple[list[Order], int | None]:
        statement = select(Order).where(
            Order.user_id == principal.user_id,
            Order.campus_id == principal.campus_id,
        )
        if cursor is not None:
            statement = statement.where(Order.id < cursor)
        statement = statement.order_by(Order.id.desc()).limit(limit + 1)
        rows = list((await self._session.execute(statement)).scalars())
        next_cursor = rows[limit].id if len(rows) > limit else None
        return rows[:limit], next_cursor

    async def get(self, principal: Principal, order_no: str) -> Order:
        return await self._get_order(principal, order_no)

    async def ensure_door_markable(self, principal: Principal, order_no: str) -> Order:
        order = await self._get_order(principal, order_no)
        self._assert_door_markable(principal, order)
        return order

    async def set_door_photo(
        self, principal: Principal, order_no: str, relative_path: str
    ) -> Order:
        order = await self._get_order(principal, order_no, for_update=True)
        self._assert_door_markable(principal, order)
        order.door_photo_path = relative_path
        order.door_marked_at = datetime.now(UTC)
        await self._session.commit()
        return order

    def _assert_door_markable(self, principal: Principal, order: Order) -> None:
        if principal.role is not Role.STUDENT or order.user_id != principal.user_id:
            raise DomainError(ErrorCode.DATA_SCOPE_DENIED, "仅下单学生可标记放门口")
        if order.status not in (OrderStatus.PAID.value, OrderStatus.ACCEPTED.value):
            raise DomainError(ErrorCode.STATE_CONFLICT, "当前状态不可标记放门口")
        if not needs_pickup(order.delivery_mode):
            raise DomainError(ErrorCode.INVALID_PARAM, "自送订单无需门口拍照")

    # ---------- transitions ----------

    async def cancel(self, principal: Principal, order_no: str) -> Order:
        order = await self._get_order(principal, order_no, for_update=True)
        target = state_machine.transition(
            OrderStatus(order.status), OrderAction.CANCEL, principal.role
        )
        result = await self._session.execute(
            update(Order)
            .where(Order.id == order.id, Order.status == order.status)
            .values(status=target.value, version=Order.version + 1)
        )
        if getattr(result, "rowcount", 0) == 0:
            raise DomainError(ErrorCode.STATE_CONFLICT, "订单状态已变化，请刷新后重试")

        await self._release_slot(order.pickup_slot_id)
        await self._release_slot(order.return_slot_id)
        if order.discount_cents > 0:
            await CouponService(self._session).release_for_order(order.id)
        self._session.add(
            OrderStatusLog(
                order_id=order.id,
                from_status=order.status,
                to_status=target.value,
                operator_id=principal.user_id,
                remark="用户取消",
            )
        )
        notify_order_status(self._session, order, target.value)
        await self._session.commit()
        order.status = target.value
        return order

    async def pay_mock(self, principal: Principal, order_no: str) -> Order:
        order = await self._get_order(principal, order_no, for_update=True)
        target = state_machine.transition(
            OrderStatus(order.status), OrderAction.PAY, principal.role
        )
        result = await self._session.execute(
            update(Order)
            .where(Order.id == order.id, Order.status == order.status)
            .values(
                status=target.value,
                pay_status="PAID",
                version=Order.version + 1,
            )
        )
        if getattr(result, "rowcount", 0) == 0:
            raise DomainError(ErrorCode.STATE_CONFLICT, "订单状态已变化，请刷新后重试")

        self._session.add(
            OrderStatusLog(
                order_id=order.id,
                from_status=order.status,
                to_status=target.value,
                operator_id=principal.user_id,
                remark="Mock 支付",
            )
        )
        notify_order_status(self._session, order, target.value)
        await notify_staff_new_order(self._session, order)
        PaymentService(self._session).record_paid(order)
        await self._session.commit()
        order.status = target.value
        order.pay_status = "PAID"
        return order

    # ---------- internals ----------

    async def _get_store(self, store_id: int, principal: Principal) -> Store:
        store = await self._session.get(Store, store_id)
        if store is None or store.campus_id != principal.campus_id:
            raise DomainError(ErrorCode.NOT_FOUND, "网点不存在")
        if store.status != "ACTIVE":
            raise DomainError(ErrorCode.NOT_FOUND, "网点暂停营业")
        return store

    async def _load_services(
        self, store_id: int, items: list[QuoteItemIn]
    ) -> dict[int, ServiceItem]:
        ids = {item.service_id for item in items}
        statement = select(ServiceItem).where(
            ServiceItem.id.in_(ids),
            ServiceItem.store_id == store_id,
            ServiceItem.status == "ACTIVE",
        )
        rows = (await self._session.execute(statement)).scalars()
        return {row.id: row for row in rows}

    def _price(
        self,
        store: Store,
        items: list[QuoteItemIn],
        delivery_mode: DeliveryMode,
        services: dict[int, ServiceItem],
        discount: Money | None = None,
    ) -> tuple[list[QuoteLineOut], Quote]:
        line_items: list[LineItem] = []
        lines: list[QuoteLineOut] = []
        for item in items:
            service = services.get(item.service_id)
            if service is None:
                raise DomainError(ErrorCode.INVALID_PARAM, f"服务项不可用：{item.service_id}")
            money = Money(service.price_cents)
            line_items.append(
                LineItem(
                    name=service.name,
                    unit_type=UnitType(service.unit_type),
                    unit_price=money,
                    quantity=item.quantity,
                )
            )
            lines.append(
                QuoteLineOut(
                    service_id=service.id,
                    name=service.name,
                    unit_type=service.unit_type,
                    unit_price_cents=money.cents,
                    quantity=item.quantity,
                    amount_cents=(money * item.quantity).cents,
                )
            )

        fees = StoreFees(
            pickup_fee=Money(store.pickup_fee_cents),
            return_fee=Money(store.return_fee_cents),
        )
        result = compute_quote(line_items, delivery_mode, fees, discount=discount or Money.zero())
        return lines, result

    def _assert_quote_matches(
        self, payload: dict[str, object], principal: Principal, request: OrderCreateRequest
    ) -> None:
        if payload.get("u") != principal.user_id:
            raise DomainError(ErrorCode.QUOTE_EXPIRED, "报价与当前账号不匹配")
        if payload.get("s") != request.store_id:
            raise DomainError(ErrorCode.QUOTE_EXPIRED, "报价与网点不匹配，请重新试算")
        if payload.get("m") != request.delivery_mode.value:
            raise DomainError(ErrorCode.QUOTE_EXPIRED, "取送方式已变化，请重新试算")
        requested = sorted([[item.service_id, item.quantity] for item in request.items])
        if payload.get("i") != requested:
            raise DomainError(ErrorCode.QUOTE_EXPIRED, "服务项已变化，请重新试算")

        token_coupon = payload.get("c")
        requested_coupon = (request.coupon_code or "").strip().upper() or None
        if token_coupon != requested_coupon:
            raise DomainError(ErrorCode.QUOTE_EXPIRED, "优惠券已变化，请重新试算")

    async def _reserve_slot(self, slot_id: int, store_id: int, leg: str) -> None:
        result = await self._session.execute(
            update(SlotCapacity)
            .where(
                SlotCapacity.id == slot_id,
                SlotCapacity.store_id == store_id,
                SlotCapacity.leg_type == leg,
                SlotCapacity.used + 1 <= SlotCapacity.capacity,
            )
            .values(
                used=SlotCapacity.used + 1,
                version=SlotCapacity.version + 1,
            )
            .returning(SlotCapacity.id)
        )
        if result.first() is None:
            slot = await self._session.get(SlotCapacity, slot_id)
            if slot is None or slot.store_id != store_id or slot.leg_type != leg:
                raise DomainError(ErrorCode.NOT_FOUND, "所选时段不存在")
            raise DomainError(ErrorCode.SLOT_FULL, "该时段已约满，请选择其他时段")

    async def _release_slot(self, slot_id: int | None) -> None:
        if slot_id is None:
            return
        await self._session.execute(
            update(SlotCapacity)
            .where(SlotCapacity.id == slot_id, SlotCapacity.used > 0)
            .values(
                used=SlotCapacity.used - 1,
                version=SlotCapacity.version + 1,
            )
        )

    async def _find_by_idempotency(self, user_id: int, key: str) -> Order | None:
        statement = select(Order).where(Order.user_id == user_id, Order.idempotency_key == key)
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def _get_order(
        self, principal: Principal, order_no: str, *, for_update: bool = False
    ) -> Order:
        statement = select(Order).where(Order.order_no == order_no)
        if for_update:
            statement = statement.with_for_update()
        order = (await self._session.execute(statement)).scalar_one_or_none()
        if order is None:
            raise DomainError(ErrorCode.NOT_FOUND, "订单不存在")
        self._assert_scope(principal, order)
        return order

    def _assert_scope(self, principal: Principal, order: Order) -> None:
        if principal.role is Role.STUDENT and order.user_id != principal.user_id:
            raise DomainError(ErrorCode.DATA_SCOPE_DENIED, "无权访问该订单")
        if principal.role is Role.STAFF and order.store_id != principal.store_id:
            raise DomainError(ErrorCode.DATA_SCOPE_DENIED, "无权访问该订单")

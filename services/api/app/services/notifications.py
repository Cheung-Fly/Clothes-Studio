from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Principal
from app.domain.order.status import OrderStatus
from app.models.feedback import Notification
from app.models.identity import StaffProfile
from app.models.order import Order

_STATUS_COPY: dict[str, tuple[str, str]] = {
    "ACCEPTED": ("网点已接单", "订单 {no} 已接单，请留意取件时段"),
    "PICKING": ("取件中", "取件员正在前往 {no}"),
    "PICKED": ("已取件", "订单 {no} 已取件，开始洗涤"),
    "READY": ("洗涤完成", "订单 {no} 已洗涤完成"),
    "DELIVERING": ("送回中", "订单 {no} 正在送回"),
    "COMPLETED": ("订单完成", "订单 {no} 已完成，欢迎评价"),
    "REFUNDING": ("退款处理中", "订单 {no} 已进入退款流程"),
    "REFUNDED": ("已退款", "订单 {no} 已退款"),
    "CANCELLED": ("订单已取消", "订单 {no} 已取消"),
}


def notify_order_status(session: AsyncSession, order: Order, status: str) -> None:
    """状态变更时给学生写一条站内信。"""
    if status == OrderStatus.PAID.value:
        title, body = "订单已支付", "订单 {no} 已支付，等待网点接单"
    else:
        copy = _STATUS_COPY.get(status)
        if copy is None:
            return
        title, body = copy
    session.add(
        Notification(
            user_id=order.user_id,
            type="ORDER_STATUS",
            title=title,
            body=body.format(no=order.order_no),
            order_no=order.order_no,
        )
    )


async def notify_staff_new_order(session: AsyncSession, order: Order) -> None:
    """支付成功后提醒网点员工。"""
    statement = select(StaffProfile.user_id).where(StaffProfile.store_id == order.store_id)
    staff_ids = list((await session.execute(statement)).scalars())
    for user_id in staff_ids:
        session.add(
            Notification(
                user_id=user_id,
                type="NEW_ORDER",
                title="有新订单待接单",
                body=f"订单 {order.order_no} 已支付，请及时接单",
                order_no=order.order_no,
            )
        )


class NotificationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(
        self, principal: Principal, cursor: int | None, limit: int
    ) -> tuple[list[Notification], int, int | None]:
        statement = select(Notification).where(Notification.user_id == principal.user_id)
        if cursor is not None:
            statement = statement.where(Notification.id < cursor)
        statement = statement.order_by(Notification.id.desc()).limit(limit + 1)
        rows = list((await self._session.execute(statement)).scalars())
        next_cursor = rows[limit].id if len(rows) > limit else None

        unread = await self._session.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == principal.user_id,
                Notification.read_at.is_(None),
            )
        )
        return rows[:limit], int(unread or 0), next_cursor

    async def mark_read(self, principal: Principal, notification_id: int) -> Notification:
        notification = await self._session.get(Notification, notification_id)
        if notification is None or notification.user_id != principal.user_id:
            raise DomainError(ErrorCode.NOT_FOUND, "消息不存在")
        if notification.read_at is None:
            notification.read_at = datetime.now(UTC)
            await self._session.commit()
        return notification

    async def mark_all_read(self, principal: Principal) -> None:
        await self._session.execute(
            update(Notification)
            .where(
                Notification.user_id == principal.user_id,
                Notification.read_at.is_(None),
            )
            .values(read_at=datetime.now(UTC))
        )
        await self._session.commit()

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class Order(IdMixin, TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key", name="uq_order_idempotency"),)

    public_id: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    order_no: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), index=True)
    delivery_mode: Mapped[str] = mapped_column(String(16))

    pickup_slot_id: Mapped[int | None] = mapped_column(
        ForeignKey("slot_capacities.id"), nullable=True
    )
    return_slot_id: Mapped[int | None] = mapped_column(
        ForeignKey("slot_capacities.id"), nullable=True
    )

    subtotal_cents: Mapped[int] = mapped_column(Integer)
    delivery_fee_cents: Mapped[int] = mapped_column(Integer, default=0)
    discount_cents: Mapped[int] = mapped_column(Integer, default=0)
    total_cents: Mapped[int] = mapped_column(Integer)
    pay_status: Mapped[str] = mapped_column(String(16), default="UNPAID")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    door_photo_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    door_marked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=0)


class OrderItem(IdMixin, TimestampMixin, Base):
    __tablename__ = "order_items"

    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    service_id: Mapped[int | None] = mapped_column(ForeignKey("service_items.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(64))
    unit_type: Mapped[str] = mapped_column(String(16))
    unit_price_cents: Mapped[int] = mapped_column(Integer)
    quantity: Mapped[int] = mapped_column(Integer)


class OrderStatusLog(IdMixin, Base):
    __tablename__ = "order_status_logs"

    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    to_status: Mapped[str] = mapped_column(String(16))
    operator_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

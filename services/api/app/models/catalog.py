from __future__ import annotations

from datetime import date, time

from sqlalchemy import (
    Date,
    ForeignKey,
    Integer,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class ServiceItem(IdMixin, TimestampMixin, Base):
    __tablename__ = "service_items"

    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    category: Mapped[str] = mapped_column(String(32), index=True)
    name: Mapped[str] = mapped_column(String(64))
    unit_type: Mapped[str] = mapped_column(String(16))
    price_cents: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", index=True)


class TimeSlot(IdMixin, TimestampMixin, Base):
    """时段模板：按星期几定义营业时段。"""

    __tablename__ = "time_slots"
    __table_args__ = (
        UniqueConstraint("store_id", "weekday", "start_time", name="uq_slot_template"),
    )

    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    weekday: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)


class SlotCapacity(IdMixin, TimestampMixin, Base):
    """网点 × 日期 × 时段 × 腿的容量，扣减以数据库原子更新为准。"""

    __tablename__ = "slot_capacities"
    __table_args__ = (
        UniqueConstraint(
            "store_id", "slot_date", "start_time", "leg_type", name="uq_slot_capacity"
        ),
    )

    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    slot_date: Mapped[date] = mapped_column(Date, index=True)
    start_time: Mapped[time] = mapped_column(Time)
    leg_type: Mapped[str] = mapped_column(String(8))
    capacity: Mapped[int] = mapped_column(Integer)
    used: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[int] = mapped_column(Integer, default=0)

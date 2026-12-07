from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class Notification(IdMixin, TimestampMixin, Base):
    __tablename__ = "notifications"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str] = mapped_column(String(32), default="ORDER_STATUS")
    title: Mapped[str] = mapped_column(String(64))
    body: Mapped[str] = mapped_column(String(255))
    order_no: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Review(IdMixin, TimestampMixin, Base):
    __tablename__ = "reviews"

    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), unique=True, index=True)
    order_no: Mapped[str] = mapped_column(String(32), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    rating: Mapped[int] = mapped_column()
    tags: Mapped[str | None] = mapped_column(String(120), nullable=True)
    content: Mapped[str | None] = mapped_column(String(500), nullable=True)

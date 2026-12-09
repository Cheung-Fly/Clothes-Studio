from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class MerchantProfile(IdMixin, TimestampMixin, Base):
    """商家资质档案：提交营业资质，管理员审核通过后角色升级为 MERCHANT。"""

    __tablename__ = "merchant_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.id"), index=True)
    business_name: Mapped[str] = mapped_column(String(64))
    contact_name: Mapped[str] = mapped_column(String(32))
    contact_phone: Mapped[str] = mapped_column(String(32))
    license_no: Mapped[str] = mapped_column(String(64))
    license_path: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    base_price_cents: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="PENDING", index=True)
    review_note: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MerchantService(IdMixin, TimestampMixin, Base):
    """商家服务套餐：学生直选商家时可按套餐下单。"""

    __tablename__ = "merchant_services"

    merchant_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    price_cents: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", index=True)


class TidyTask(IdMixin, TimestampMixin, Base):
    """宿舍内务整理需求单：校园接单广场 / 直选商家。"""

    __tablename__ = "tidy_tasks"

    public_id: Mapped[str] = mapped_column(
        String(36), unique=True, index=True, default=lambda: str(uuid4())
    )
    task_no: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.id"), index=True)
    publisher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    taker_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    source: Mapped[str] = mapped_column(String(16), default="PLAZA")
    title: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(String(500))
    requirements: Mapped[str | None] = mapped_column(String(500), nullable=True)
    amount_cents: Mapped[int] = mapped_column(Integer)
    building_id: Mapped[int | None] = mapped_column(
        ForeignKey("buildings.id"), nullable=True, index=True
    )
    room: Mapped[str | None] = mapped_column(String(32), nullable=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    merchant_service_id: Mapped[int | None] = mapped_column(
        ForeignKey("merchant_services.id"), nullable=True
    )
    service_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="PUBLISHED", index=True)
    pay_status: Mapped[str] = mapped_column(String(16), default="UNPAID")
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TidyPayment(IdMixin, TimestampMixin, Base):
    """内务订单托管流水（Mock 渠道）。"""

    __tablename__ = "tidy_payments"

    task_id: Mapped[int] = mapped_column(ForeignKey("tidy_tasks.id"), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    channel: Mapped[str] = mapped_column(String(16), default="MOCK")
    trade_no: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    amount_cents: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="PAID", index=True)


class TidyReview(IdMixin, TimestampMixin, Base):
    __tablename__ = "tidy_reviews"

    task_id: Mapped[int] = mapped_column(ForeignKey("tidy_tasks.id"), unique=True, index=True)
    task_no: Mapped[str] = mapped_column(String(32), index=True)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    taker_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    rating: Mapped[int] = mapped_column(Integer)
    tags: Mapped[str | None] = mapped_column(String(120), nullable=True)
    content: Mapped[str | None] = mapped_column(String(500), nullable=True)


class TidyMessage(IdMixin, TimestampMixin, Base):
    __tablename__ = "tidy_messages"

    task_id: Mapped[int] = mapped_column(ForeignKey("tidy_tasks.id"), index=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    content: Mapped[str] = mapped_column(String(500))

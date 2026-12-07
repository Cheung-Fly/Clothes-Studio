from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class Campus(IdMixin, TimestampMixin, Base):
    __tablename__ = "campuses"

    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE")


class Building(IdMixin, TimestampMixin, Base):
    __tablename__ = "buildings"

    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.id"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)


class Store(IdMixin, TimestampMixin, Base):
    __tablename__ = "stores"

    campus_id: Mapped[int] = mapped_column(ForeignKey("campuses.id"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    address: Mapped[str] = mapped_column(String(255))
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    pickup_fee_cents: Mapped[int] = mapped_column(Integer, default=0)
    return_fee_cents: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", index=True)


class StoreBuilding(IdMixin, TimestampMixin, Base):
    __tablename__ = "store_buildings"
    __table_args__ = (UniqueConstraint("store_id", "building_id", name="uq_store_building"),)

    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id"), index=True)
    distance_m: Mapped[int] = mapped_column(Integer, default=0)

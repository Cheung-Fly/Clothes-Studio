from __future__ import annotations

from datetime import date, time
from typing import Literal

from pydantic import BaseModel, Field

UnitType = Literal["PIECE", "BUCKET", "BAG"]
LegType = Literal["PICKUP", "RETURN"]


class StoreCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    address: str = Field(min_length=1, max_length=255)
    pickup_fee_cents: int = Field(ge=0, le=100000)
    return_fee_cents: int = Field(ge=0, le=100000)
    longitude: float | None = None
    latitude: float | None = None


class StoreUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    address: str | None = Field(default=None, min_length=1, max_length=255)
    pickup_fee_cents: int | None = Field(default=None, ge=0, le=100000)
    return_fee_cents: int | None = Field(default=None, ge=0, le=100000)
    status: Literal["ACTIVE", "PAUSED"] | None = None


class StoreAdminOut(BaseModel):
    id: int
    name: str
    address: str
    pickup_fee_cents: int
    return_fee_cents: int
    status: str


class ServiceCreate(BaseModel):
    category: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=64)
    unit_type: UnitType
    price_cents: int = Field(ge=0, le=1000000)


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    price_cents: int | None = Field(default=None, ge=0, le=1000000)
    status: Literal["ACTIVE", "INACTIVE"] | None = None


class SlotUpsert(BaseModel):
    slot_date: date
    start_time: time
    leg_type: LegType
    capacity: int = Field(ge=0, le=1000)


class ServiceAdminOut(BaseModel):
    id: int
    category: str
    name: str
    unit_type: str
    price_cents: int
    status: str


class SlotAdminOut(BaseModel):
    id: int
    slot_date: str
    start_time: str
    leg_type: str
    capacity: int
    used: int

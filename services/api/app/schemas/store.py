from __future__ import annotations

from pydantic import BaseModel


class StoreSummary(BaseModel):
    id: int
    name: str
    address: str
    distance_m: int | None = None
    pickup_fee_cents: int
    return_fee_cents: int


class ServiceOut(BaseModel):
    id: int
    category: str
    name: str
    unit_type: str
    price_cents: int


class StoreDetail(StoreSummary):
    services: list[ServiceOut]


class SlotOut(BaseModel):
    id: int
    slot_date: str
    start_time: str
    leg_type: str
    capacity: int
    used: int
    remaining: int

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.order import OrderOut


class ReasonRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=200)


class PickupBatch(BaseModel):
    slot_id: int
    start_time: str
    order_count: int
    orders: list[OrderOut]


class PickupBatchResponse(BaseModel):
    date: str
    batches: list[PickupBatch]

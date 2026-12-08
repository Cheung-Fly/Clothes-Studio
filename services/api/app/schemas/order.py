from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.domain.pricing.engine import DeliveryMode


class QuoteItemIn(BaseModel):
    service_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=99)


class QuoteRequest(BaseModel):
    store_id: int = Field(gt=0)
    delivery_mode: DeliveryMode
    items: list[QuoteItemIn] = Field(min_length=1, max_length=20)
    coupon_code: str | None = Field(default=None, max_length=32)


class QuoteLineOut(BaseModel):
    service_id: int
    name: str
    unit_type: str
    unit_price_cents: int
    quantity: int
    amount_cents: int


class QuoteResponse(BaseModel):
    lines: list[QuoteLineOut]
    subtotal_cents: int
    delivery_fee_cents: int
    express_fee_cents: int
    floor_fee_cents: int
    discount_cents: int
    total_cents: int
    quote_token: str
    expires_in: int
    coupon_code: str | None = None


class OrderCreateRequest(BaseModel):
    store_id: int = Field(gt=0)
    delivery_mode: DeliveryMode
    items: list[QuoteItemIn] = Field(min_length=1, max_length=20)
    pickup_slot_id: int | None = Field(default=None, gt=0)
    return_slot_id: int | None = Field(default=None, gt=0)
    remark: str | None = Field(default=None, max_length=200)
    quote_token: str = Field(min_length=1)
    coupon_code: str | None = Field(default=None, max_length=32)


class OrderOut(BaseModel):
    order_no: str
    status: str
    delivery_mode: str
    store_id: int
    subtotal_cents: int
    delivery_fee_cents: int
    discount_cents: int = 0
    total_cents: int
    pay_status: str
    pickup_slot_id: int | None
    return_slot_id: int | None
    remark: str | None
    created_at: datetime
    building_name: str | None = None
    door_photo: bool = False
    door_marked_at: datetime | None = None
    reviewed: bool = False


class OrderListResponse(BaseModel):
    items: list[OrderOut]
    next_cursor: int | None = None

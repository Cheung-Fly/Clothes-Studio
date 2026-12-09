from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class RefundCreate(BaseModel):
    reason: str = Field(min_length=1, max_length=200)


class RefundOut(BaseModel):
    id: int
    order_no: str
    amount_cents: int
    reason: str
    status: str
    created_at: datetime


class RefundableOrder(BaseModel):
    order_no: str
    total_cents: int
    status: str
    created_at: datetime


class PaymentInitiateOut(BaseModel):
    trade_no: str
    channel: str
    amount_cents: int


class PaymentCallbackIn(BaseModel):
    trade_no: str = Field(min_length=1, max_length=64)
    status: Literal["PAID", "FAILED"]
    signature: str = Field(min_length=1)

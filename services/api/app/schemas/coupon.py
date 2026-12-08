from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class CouponCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=64)
    type: Literal["FIXED", "PERCENT"]
    value: int = Field(gt=0)
    min_order_cents: int = Field(default=0, ge=0)
    valid_from: datetime
    valid_to: datetime


class CouponOut(BaseModel):
    id: int
    code: str
    name: str
    type: str
    value: int
    min_order_cents: int
    valid_from: datetime
    valid_to: datetime
    status: str
    used_at: datetime | None = None

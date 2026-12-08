from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class PaymentOut(BaseModel):
    id: int
    order_id: int
    channel: str
    trade_no: str
    amount_cents: int
    status: str
    created_at: datetime

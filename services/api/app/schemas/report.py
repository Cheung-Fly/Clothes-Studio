from __future__ import annotations

from pydantic import BaseModel


class DailyPoint(BaseModel):
    date: str
    orders: int
    revenue_cents: int


class ServiceStat(BaseModel):
    name: str
    quantity: int
    amount_cents: int


class ReportSummary(BaseModel):
    from_date: str
    to_date: str
    orders_total: int
    orders_completed: int
    orders_cancelled: int
    revenue_cents: int
    avg_rating: float | None
    daily: list[DailyPoint]
    top_services: list[ServiceStat]

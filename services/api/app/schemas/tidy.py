from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class CampusOut(BaseModel):
    id: int
    code: str
    name: str


class BuildingOut(BaseModel):
    id: int
    name: str


class CampusSwitchRequest(BaseModel):
    campus_id: int = Field(gt=0)


class MerchantApplyOut(BaseModel):
    id: int
    user_id: int
    business_name: str
    contact_name: str
    contact_phone: str
    license_no: str
    description: str | None
    base_price_cents: int
    status: str
    review_note: str | None
    created_at: datetime


class MerchantPublicOut(BaseModel):
    user_id: int
    business_name: str
    description: str | None
    base_price_cents: int
    contact_name: str


class MerchantReviewRequest(BaseModel):
    approve: bool
    note: str | None = Field(default=None, max_length=200)


class TidyTaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=500)
    requirements: str | None = Field(default=None, max_length=500)
    amount_cents: int = Field(ge=1, le=100000)
    building_id: int | None = Field(default=None, gt=0)
    room: str | None = Field(default=None, max_length=32)
    scheduled_at: datetime | None = None
    merchant_user_id: int | None = Field(default=None, gt=0)


class TidyTaskOut(BaseModel):
    task_no: str
    title: str
    description: str
    requirements: str | None
    amount_cents: int
    status: str
    source: str
    building_id: int | None
    building_name: str | None
    room: str | None
    scheduled_at: datetime | None
    created_at: datetime
    accepted_at: datetime | None
    completed_at: datetime | None
    publisher_id: int
    publisher_name: str
    taker_user_id: int | None
    taker_name: str | None
    is_publisher: bool
    is_taker: bool
    can_accept: bool
    can_chat: bool


class TidyTaskListResponse(BaseModel):
    published: list[TidyTaskOut]
    taken: list[TidyTaskOut]


class TidyMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=500)


class TidyMessageOut(BaseModel):
    id: int
    sender_id: int
    sender_name: str
    content: str
    created_at: datetime

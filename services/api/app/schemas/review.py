from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    tags: list[str] = Field(default_factory=list, max_length=6)
    content: str | None = Field(default=None, max_length=500)

    @field_validator("tags")
    @classmethod
    def _strip_tags(cls, value: list[str]) -> list[str]:
        return [tag.strip() for tag in value if tag.strip()]


class ReviewOut(BaseModel):
    id: int
    order_no: str
    rating: int
    tags: list[str]
    content: str | None
    created_at: datetime


class ReviewListResponse(BaseModel):
    items: list[ReviewOut]
    average_rating: float | None = None

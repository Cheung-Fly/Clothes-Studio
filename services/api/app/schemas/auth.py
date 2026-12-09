from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    account: str = Field(min_length=1, max_length=64, description="学号 / 手机号 / 员工账号")
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class MeResponse(BaseModel):
    public_id: str
    role: str
    display_name: str
    campus_id: int
    campus_name: str | None = None
    store_id: int | None = None
    phone_masked: str | None = None
    merchant_status: str | None = None

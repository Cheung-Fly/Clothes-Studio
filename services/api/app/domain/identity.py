from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Role(StrEnum):
    STUDENT = "STUDENT"
    STAFF = "STAFF"
    ADMIN = "ADMIN"
    MERCHANT = "MERCHANT"


@dataclass(frozen=True, slots=True)
class Principal:
    """请求身份：由 access token 解出，并回查数据库确认账号有效。"""

    user_id: int
    public_id: str
    role: Role
    campus_id: int
    store_id: int | None = None

    @property
    def is_staff(self) -> bool:
        return self.role in (Role.STAFF, Role.ADMIN)

    @property
    def is_admin(self) -> bool:
        return self.role is Role.ADMIN

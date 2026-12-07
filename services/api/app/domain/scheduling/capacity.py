from __future__ import annotations

from dataclasses import dataclass, replace

from app.core.errors import DomainError, ErrorCode


@dataclass(frozen=True, slots=True)
class SlotCapacity:
    """某网点 × 日期 × 时段 × 取/送腿的容量快照，不变量：0 <= used <= capacity。"""

    capacity: int
    used: int = 0

    def __post_init__(self) -> None:
        if self.capacity < 0:
            raise ValueError("capacity must be non-negative")
        if self.used < 0:
            raise ValueError("used must be non-negative")
        if self.used > self.capacity:
            raise ValueError("used cannot exceed capacity")

    @property
    def remaining(self) -> int:
        return self.capacity - self.used

    def reserve(self, count: int = 1) -> SlotCapacity:
        if count < 1:
            raise ValueError("reserve count must be positive")
        if self.used + count > self.capacity:
            raise DomainError(
                ErrorCode.SLOT_FULL,
                "该时段已约满，请选择其他时段",
                details={"capacity": self.capacity, "used": self.used},
            )
        return replace(self, used=self.used + count)

    def release(self, count: int = 1) -> SlotCapacity:
        if count < 1:
            raise ValueError("release count must be positive")
        if self.used - count < 0:
            raise DomainError(ErrorCode.STATE_CONFLICT, "释放的容量超过已占用量")
        return replace(self, used=self.used - count)

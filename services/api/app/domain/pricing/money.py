from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Money:
    """金额以「分」存储，杜绝浮点误差。"""

    cents: int

    def __post_init__(self) -> None:
        if self.cents < 0:
            raise ValueError("money amount must be non-negative")

    def __add__(self, other: Money) -> Money:
        return Money(self.cents + other.cents)

    def __sub__(self, other: Money) -> Money:
        return Money(self.cents - other.cents)

    def __mul__(self, factor: int) -> Money:
        return Money(self.cents * factor)

    def __lt__(self, other: Money) -> bool:
        return self.cents < other.cents

    def __le__(self, other: Money) -> bool:
        return self.cents <= other.cents

    def __gt__(self, other: Money) -> bool:
        return self.cents > other.cents

    def __ge__(self, other: Money) -> bool:
        return self.cents >= other.cents

    @property
    def yuan(self) -> Decimal:
        return (Decimal(self.cents) / Decimal(100)).quantize(Decimal("0.01"))

    @classmethod
    def from_yuan(cls, value: str | int | Decimal) -> Money:
        return cls(int((Decimal(str(value)) * 100).to_integral_value()))

    @classmethod
    def zero(cls) -> Money:
        return cls(0)

    def __str__(self) -> str:
        return f"¥{self.yuan}"

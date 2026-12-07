from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from app.core.errors import DomainError, ErrorCode
from app.domain.pricing.money import Money


class UnitType(StrEnum):
    """计价单位：按件 / 按桶 / 按袋。"""

    PIECE = "PIECE"
    BUCKET = "BUCKET"
    BAG = "BAG"


class DeliveryMode(StrEnum):
    DOOR_BOTH = "DOOR_BOTH"
    DOOR_PICKUP = "DOOR_PICKUP"
    DOOR_RETURN = "DOOR_RETURN"
    SELF = "SELF"


_LEGS: dict[DeliveryMode, tuple[bool, bool]] = {
    DeliveryMode.DOOR_BOTH: (True, True),
    DeliveryMode.DOOR_PICKUP: (True, False),
    DeliveryMode.DOOR_RETURN: (False, True),
    DeliveryMode.SELF: (False, False),
}


@dataclass(frozen=True, slots=True)
class LineItem:
    name: str
    unit_type: UnitType
    unit_price: Money
    quantity: int

    def __post_init__(self) -> None:
        if self.quantity < 1:
            raise DomainError(ErrorCode.INVALID_PARAM, f"服务项「{self.name}」数量必须大于 0")
        if not self.name.strip():
            raise DomainError(ErrorCode.INVALID_PARAM, "服务项名称不能为空")

    @property
    def amount(self) -> Money:
        return self.unit_price * self.quantity


@dataclass(frozen=True, slots=True)
class StoreFees:
    pickup_fee: Money = field(default_factory=Money.zero)
    return_fee: Money = field(default_factory=Money.zero)
    free_delivery_threshold: Money = field(default_factory=Money.zero)

    def __post_init__(self) -> None:
        for fee in (self.pickup_fee, self.return_fee, self.free_delivery_threshold):
            if fee.cents < 0:
                raise DomainError(ErrorCode.INVALID_PARAM, "配送费不能为负数")


@dataclass(frozen=True, slots=True)
class Quote:
    subtotal: Money
    delivery_fee: Money
    express_fee: Money
    floor_fee: Money
    discount: Money
    total: Money

    def as_dict(self) -> dict[str, int]:
        return {
            "subtotal_cents": self.subtotal.cents,
            "delivery_fee_cents": self.delivery_fee.cents,
            "express_fee_cents": self.express_fee.cents,
            "floor_fee_cents": self.floor_fee.cents,
            "discount_cents": self.discount.cents,
            "total_cents": self.total.cents,
        }


def quote(
    items: list[LineItem],
    delivery_mode: DeliveryMode,
    fees: StoreFees,
    *,
    express_fee: Money = Money(0),
    floor_fee: Money = Money(0),
    discount: Money = Money(0),
) -> Quote:
    """计算订单金额：服务小计 + 配送费 + 加急/楼层费 - 优惠。"""
    if not items:
        raise DomainError(ErrorCode.INVALID_PARAM, "订单至少包含一项服务")

    subtotal = Money.zero()
    for item in items:
        subtotal = subtotal + item.amount

    has_pickup, has_return = _LEGS[delivery_mode]
    delivery_fee = Money.zero()
    if has_pickup:
        delivery_fee = delivery_fee + fees.pickup_fee
    if has_return:
        delivery_fee = delivery_fee + fees.return_fee
    if fees.free_delivery_threshold.cents > 0 and subtotal.cents >= (
        fees.free_delivery_threshold.cents
    ):
        delivery_fee = Money.zero()

    gross = subtotal + delivery_fee + express_fee + floor_fee
    if discount.cents > gross.cents:
        raise DomainError(ErrorCode.INVALID_PARAM, "优惠金额不能超过订单应付金额")

    return Quote(
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        express_fee=express_fee,
        floor_fee=floor_fee,
        discount=discount,
        total=gross - discount,
    )

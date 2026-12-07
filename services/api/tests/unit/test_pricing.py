from __future__ import annotations

import pytest

from app.core.errors import DomainError, ErrorCode
from app.domain.pricing.engine import (
    DeliveryMode,
    LineItem,
    StoreFees,
    UnitType,
    quote,
)
from app.domain.pricing.money import Money


def _item(price: str, qty: int = 1, unit: UnitType = UnitType.PIECE) -> LineItem:
    return LineItem(
        name="T恤普通洗", unit_type=unit, unit_price=Money.from_yuan(price), quantity=qty
    )


def test_per_piece_subtotal() -> None:
    result = quote(
        [_item("5.00", 3)],
        DeliveryMode.SELF,
        StoreFees(),
    )
    assert result.subtotal.cents == 1500
    assert result.delivery_fee.cents == 0
    assert result.total.cents == 1500


def test_per_bucket_subtotal() -> None:
    result = quote(
        [_item("19.90", 2, UnitType.BUCKET)],
        DeliveryMode.SELF,
        StoreFees(),
    )
    assert result.subtotal.cents == 3980


def test_door_both_charges_pickup_and_return() -> None:
    fees = StoreFees(pickup_fee=Money.from_yuan("3.00"), return_fee=Money.from_yuan("2.00"))
    result = quote([_item("5.00")], DeliveryMode.DOOR_BOTH, fees)
    assert result.delivery_fee.cents == 500
    assert result.total.cents == 1000


@pytest.mark.parametrize(
    ("mode", "expected_fee"),
    [
        (DeliveryMode.DOOR_BOTH, 500),
        (DeliveryMode.DOOR_PICKUP, 300),
        (DeliveryMode.DOOR_RETURN, 200),
        (DeliveryMode.SELF, 0),
    ],
)
def test_delivery_mode_fee_matrix(mode: DeliveryMode, expected_fee: int) -> None:
    fees = StoreFees(pickup_fee=Money.from_yuan("3.00"), return_fee=Money.from_yuan("2.00"))
    assert quote([_item("5.00")], mode, fees).delivery_fee.cents == expected_fee


def test_free_delivery_threshold() -> None:
    fees = StoreFees(
        pickup_fee=Money.from_yuan("3.00"),
        return_fee=Money.from_yuan("2.00"),
        free_delivery_threshold=Money.from_yuan("30.00"),
    )
    assert quote([_item("5.00", 6)], DeliveryMode.DOOR_BOTH, fees).delivery_fee.cents == 0
    assert quote([_item("5.00", 5)], DeliveryMode.DOOR_BOTH, fees).delivery_fee.cents == 500


def test_discount_and_extra_fees() -> None:
    result = quote(
        [_item("5.00", 2)],
        DeliveryMode.DOOR_BOTH,
        StoreFees(pickup_fee=Money.from_yuan("3.00"), return_fee=Money.from_yuan("2.00")),
        express_fee=Money.from_yuan("5.00"),
        floor_fee=Money.from_yuan("1.00"),
        discount=Money.from_yuan("2.00"),
    )
    assert result.total.cents == 1000 + 500 + 500 + 100 - 200


def test_discount_cannot_exceed_gross() -> None:
    with pytest.raises(DomainError) as exc:
        quote([_item("5.00")], DeliveryMode.SELF, StoreFees(), discount=Money.from_yuan("6.00"))
    assert exc.value.code is ErrorCode.INVALID_PARAM


def test_empty_items_rejected() -> None:
    with pytest.raises(DomainError):
        quote([], DeliveryMode.SELF, StoreFees())


def test_invalid_quantity_rejected() -> None:
    with pytest.raises(DomainError):
        _item("5.00", 0)


def test_money_never_negative() -> None:
    with pytest.raises(ValueError):
        Money(-1)


def test_money_yuan_round_trip() -> None:
    assert Money.from_yuan("19.99").cents == 1999
    assert str(Money(1999)) == "¥19.99"

"""履约腿判定：哪些取送方式需要上门取件 / 上门送回。"""

from __future__ import annotations

from app.domain.pricing.engine import DeliveryMode

_PICKUP_MODES = {DeliveryMode.DOOR_BOTH, DeliveryMode.DOOR_PICKUP}
_DELIVERY_MODES = {DeliveryMode.DOOR_BOTH, DeliveryMode.DOOR_RETURN}


def needs_pickup(mode: DeliveryMode | str) -> bool:
    return DeliveryMode(mode) in _PICKUP_MODES


def needs_delivery(mode: DeliveryMode | str) -> bool:
    return DeliveryMode(mode) in _DELIVERY_MODES

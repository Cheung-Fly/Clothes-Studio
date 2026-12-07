from __future__ import annotations

from enum import StrEnum

from app.domain.identity import Role

ActorRole = Role


class OrderStatus(StrEnum):
    CREATED = "CREATED"
    PAID = "PAID"
    ACCEPTED = "ACCEPTED"
    PICKING = "PICKING"
    PICKED = "PICKED"
    READY = "READY"
    DELIVERING = "DELIVERING"
    COMPLETED = "COMPLETED"
    EXCEPTION = "EXCEPTION"
    CANCELLED = "CANCELLED"
    REFUNDING = "REFUNDING"
    REFUNDED = "REFUNDED"


TERMINAL_STATUSES: frozenset[OrderStatus] = frozenset(
    {OrderStatus.COMPLETED, OrderStatus.CANCELLED, OrderStatus.REFUNDED}
)


class OrderAction(StrEnum):
    PAY = "PAY"
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    CANCEL = "CANCEL"
    START_PICKUP = "START_PICKUP"
    CONFIRM_PICKUP = "CONFIRM_PICKUP"
    RECEIVE_DROPOFF = "RECEIVE_DROPOFF"
    REPORT_EXCEPTION = "REPORT_EXCEPTION"
    RESUME = "RESUME"
    MARK_READY = "MARK_READY"
    START_DELIVERY = "START_DELIVERY"
    COMPLETE = "COMPLETE"
    REFUND_DONE = "REFUND_DONE"

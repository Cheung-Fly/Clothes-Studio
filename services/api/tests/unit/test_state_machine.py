from __future__ import annotations

import pytest

from app.core.errors import DomainError, ErrorCode
from app.domain.order.state_machine import OrderStateMachine, state_machine
from app.domain.order.status import TERMINAL_STATUSES, ActorRole, OrderAction, OrderStatus


def test_happy_path_student_order_lifecycle() -> None:
    current = OrderStatus.CREATED
    steps = [
        (OrderAction.PAY, ActorRole.STUDENT, OrderStatus.PAID),
        (OrderAction.ACCEPT, ActorRole.STAFF, OrderStatus.ACCEPTED),
        (OrderAction.START_PICKUP, ActorRole.STAFF, OrderStatus.PICKING),
        (OrderAction.CONFIRM_PICKUP, ActorRole.STAFF, OrderStatus.PICKED),
        (OrderAction.MARK_READY, ActorRole.STAFF, OrderStatus.READY),
        (OrderAction.START_DELIVERY, ActorRole.STAFF, OrderStatus.DELIVERING),
        (OrderAction.COMPLETE, ActorRole.STUDENT, OrderStatus.COMPLETED),
    ]
    for action, role, expected in steps:
        current = state_machine.transition(current, action, role)
        assert current is expected
    assert current in TERMINAL_STATUSES


def test_cancel_paid_order_enters_refunding() -> None:
    assert (
        state_machine.transition(OrderStatus.PAID, OrderAction.CANCEL, ActorRole.STUDENT)
        is OrderStatus.REFUNDING
    )
    assert (
        state_machine.transition(OrderStatus.REFUNDING, OrderAction.REFUND_DONE, ActorRole.ADMIN)
        is OrderStatus.REFUNDED
    )


def test_self_pickup_completes_from_ready() -> None:
    assert (
        state_machine.transition(OrderStatus.READY, OrderAction.COMPLETE, ActorRole.STAFF)
        is OrderStatus.COMPLETED
    )


def test_illegal_transition_is_rejected() -> None:
    with pytest.raises(DomainError) as exc:
        state_machine.transition(OrderStatus.CREATED, OrderAction.ACCEPT, ActorRole.STAFF)
    assert exc.value.code is ErrorCode.STATE_CONFLICT


def test_role_without_permission_is_rejected() -> None:
    with pytest.raises(DomainError) as exc:
        state_machine.transition(OrderStatus.PAID, OrderAction.ACCEPT, ActorRole.STUDENT)
    assert exc.value.code is ErrorCode.FORBIDDEN


def test_terminal_statuses_have_no_actions() -> None:
    machine = OrderStateMachine()
    for status in TERMINAL_STATUSES:
        assert machine.allowed_actions(status, ActorRole.ADMIN) == []


def test_allowed_actions_reflect_role() -> None:
    student_actions = set(state_machine.allowed_actions(OrderStatus.CREATED, ActorRole.STUDENT))
    assert OrderAction.PAY in student_actions
    assert OrderAction.CANCEL in student_actions
    assert OrderAction.ACCEPT not in student_actions


def test_every_status_is_reachable_from_created() -> None:
    machine = OrderStateMachine()
    seen: set[OrderStatus] = {OrderStatus.CREATED}
    frontier = [OrderStatus.CREATED]
    while frontier:
        status = frontier.pop()
        for action in OrderAction:
            for role in ActorRole:
                if machine.can_transition(status, action, role):
                    target = machine.transition(status, action, role)
                    if target not in seen:
                        seen.add(target)
                        frontier.append(target)
    assert seen == set(OrderStatus)

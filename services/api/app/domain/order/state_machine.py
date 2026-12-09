from __future__ import annotations

from dataclasses import dataclass

from app.core.errors import DomainError, ErrorCode
from app.domain.order.status import ActorRole, OrderAction, OrderStatus


@dataclass(frozen=True, slots=True)
class Transition:
    action: OrderAction
    sources: frozenset[OrderStatus]
    target: OrderStatus
    roles: frozenset[ActorRole]


_S = OrderStatus
_A = OrderAction
_R = ActorRole

TRANSITIONS: tuple[Transition, ...] = (
    Transition(
        _A.PAY,
        frozenset({_S.CREATED}),
        _S.PAID,
        frozenset({_R.STUDENT, _R.ADMIN}),
    ),
    Transition(
        _A.CANCEL,
        frozenset({_S.CREATED}),
        _S.CANCELLED,
        frozenset({_R.STUDENT, _R.ADMIN}),
    ),
    Transition(
        _A.CANCEL,
        frozenset({_S.PAID}),
        _S.REFUNDING,
        frozenset({_R.STUDENT, _R.ADMIN}),
    ),
    Transition(
        _A.ACCEPT,
        frozenset({_S.PAID}),
        _S.ACCEPTED,
        frozenset({_R.STAFF, _R.ADMIN}),
    ),
    Transition(
        _A.REJECT,
        frozenset({_S.PAID}),
        _S.REFUNDING,
        frozenset({_R.STAFF, _R.ADMIN}),
    ),
    Transition(
        _A.START_PICKUP,
        frozenset({_S.ACCEPTED}),
        _S.PICKING,
        frozenset({_R.STAFF, _R.ADMIN}),
    ),
    Transition(
        _A.CONFIRM_PICKUP,
        frozenset({_S.PICKING}),
        _S.PICKED,
        frozenset({_R.STAFF, _R.ADMIN}),
    ),
    Transition(
        _A.RECEIVE_DROPOFF,
        frozenset({_S.ACCEPTED}),
        _S.PICKED,
        frozenset({_R.STAFF, _R.ADMIN}),
    ),
    Transition(
        _A.REPORT_EXCEPTION,
        frozenset({_S.PICKING, _S.DELIVERING}),
        _S.EXCEPTION,
        frozenset({_R.STAFF, _R.ADMIN}),
    ),
    Transition(
        _A.RESUME,
        frozenset({_S.EXCEPTION}),
        _S.ACCEPTED,
        frozenset({_R.STAFF, _R.ADMIN}),
    ),
    Transition(
        _A.MARK_READY,
        frozenset({_S.PICKED}),
        _S.READY,
        frozenset({_R.STAFF, _R.ADMIN}),
    ),
    Transition(
        _A.START_DELIVERY,
        frozenset({_S.READY}),
        _S.DELIVERING,
        frozenset({_R.STAFF, _R.ADMIN}),
    ),
    Transition(
        _A.COMPLETE,
        frozenset({_S.DELIVERING}),
        _S.COMPLETED,
        frozenset({_R.STAFF, _R.ADMIN, _R.STUDENT}),
    ),
    Transition(
        _A.COMPLETE,
        frozenset({_S.READY}),
        _S.COMPLETED,
        frozenset({_R.STAFF, _R.ADMIN}),
    ),
    Transition(
        _A.REFUND_DONE,
        frozenset({_S.REFUNDING}),
        _S.REFUNDED,
        frozenset({_R.ADMIN}),
    ),
)


class OrderStateMachine:
    """表驱动的订单状态机：任何状态变更都必须经过这里。"""

    def __init__(self, transitions: tuple[Transition, ...] = TRANSITIONS) -> None:
        self._transitions = transitions
        self._by_action: dict[OrderAction, list[Transition]] = {}
        for transition in transitions:
            self._by_action.setdefault(transition.action, []).append(transition)

    def transition(
        self,
        current: OrderStatus,
        action: OrderAction,
        role: ActorRole,
    ) -> OrderStatus:
        for transition in self._by_action.get(action, []):
            if current not in transition.sources:
                continue
            if role not in transition.roles:
                raise DomainError(
                    ErrorCode.FORBIDDEN,
                    f"当前角色无权执行 {action.value}",
                )
            return transition.target
        raise DomainError(
            ErrorCode.STATE_CONFLICT,
            f"订单状态 {current.value} 不允许执行 {action.value}",
            details={"current": current.value, "action": action.value},
        )

    def can_transition(self, current: OrderStatus, action: OrderAction, role: ActorRole) -> bool:
        for transition in self._by_action.get(action, []):
            if current in transition.sources and role in transition.roles:
                return True
        return False

    def allowed_actions(self, current: OrderStatus, role: ActorRole) -> list[OrderAction]:
        allowed: list[OrderAction] = []
        for transition in self._transitions:
            if (
                current in transition.sources
                and role in transition.roles
                and transition.action not in allowed
            ):
                allowed.append(transition.action)
        return allowed


state_machine = OrderStateMachine()

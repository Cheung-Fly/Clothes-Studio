from __future__ import annotations

from enum import StrEnum

from app.core.errors import DomainError, ErrorCode


class TidyStatus(StrEnum):
    PUBLISHED = "PUBLISHED"
    ACCEPTED = "ACCEPTED"
    IN_PROGRESS = "IN_PROGRESS"
    SUBMITTED = "SUBMITTED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class TidyAction(StrEnum):
    ACCEPT = "ACCEPT"
    START = "START"
    SUBMIT = "SUBMIT"
    CONFIRM = "CONFIRM"
    CANCEL = "CANCEL"


_TRANSITIONS: dict[TidyAction, tuple[set[TidyStatus], TidyStatus]] = {
    TidyAction.ACCEPT: ({TidyStatus.PUBLISHED}, TidyStatus.ACCEPTED),
    TidyAction.START: ({TidyStatus.ACCEPTED}, TidyStatus.IN_PROGRESS),
    TidyAction.SUBMIT: ({TidyStatus.IN_PROGRESS}, TidyStatus.SUBMITTED),
    TidyAction.CONFIRM: ({TidyStatus.SUBMITTED}, TidyStatus.COMPLETED),
    TidyAction.CANCEL: (
        {TidyStatus.PUBLISHED, TidyStatus.ACCEPTED},
        TidyStatus.CANCELLED,
    ),
}


def next_status(current: TidyStatus, action: TidyAction) -> TidyStatus:
    rule = _TRANSITIONS.get(action)
    if rule is None or current not in rule[0]:
        raise DomainError(ErrorCode.STATE_CONFLICT, "当前状态不支持该操作")
    return rule[1]

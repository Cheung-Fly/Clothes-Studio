from __future__ import annotations

import pytest

from app.core.errors import DomainError, ErrorCode
from app.domain.scheduling.capacity import SlotCapacity


def test_reserve_until_full() -> None:
    slot = SlotCapacity(capacity=2)
    slot = slot.reserve()
    assert slot.remaining == 1
    slot = slot.reserve()
    assert slot.remaining == 0
    with pytest.raises(DomainError) as exc:
        slot.reserve()
    assert exc.value.code is ErrorCode.SLOT_FULL


def test_release_returns_capacity() -> None:
    slot = SlotCapacity(capacity=2, used=2)
    slot = slot.release()
    assert slot.remaining == 1


def test_release_beyond_used_is_rejected() -> None:
    with pytest.raises(DomainError) as exc:
        SlotCapacity(capacity=2, used=1).release(2)
    assert exc.value.code is ErrorCode.STATE_CONFLICT


def test_invalid_invariants_rejected() -> None:
    with pytest.raises(ValueError):
        SlotCapacity(capacity=-1)
    with pytest.raises(ValueError):
        SlotCapacity(capacity=1, used=2)

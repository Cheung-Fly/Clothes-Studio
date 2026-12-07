from __future__ import annotations

import pytest

from app.core.pii import decrypt_pii, encrypt_pii, mask_phone, phone_lookup_hash

KEY = "unit-test-pii-key-0123456789abcdef"


def test_encrypt_decrypt_roundtrip() -> None:
    token = encrypt_pii("13800001234", key=KEY)
    assert token != "13800001234"
    assert decrypt_pii(token, key=KEY) == "13800001234"


def test_ciphertext_is_randomized() -> None:
    assert encrypt_pii("13800001234", key=KEY) != encrypt_pii("13800001234", key=KEY)


def test_decrypt_with_wrong_key_fails() -> None:
    token = encrypt_pii("13800001234", key=KEY)
    with pytest.raises(Exception):  # noqa: B017 - 底层抛 InvalidTag
        decrypt_pii(token, key="another-key-0123456789abcdef")


def test_phone_hash_is_stable_and_normalized() -> None:
    assert phone_lookup_hash("138-0000-1234", key=KEY) == phone_lookup_hash("13800001234", key=KEY)


def test_mask_phone() -> None:
    assert mask_phone("13800001234") == "138****1234"
    assert mask_phone("123") == "***"

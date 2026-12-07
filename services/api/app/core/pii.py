from __future__ import annotations

import base64
import hashlib
import hmac
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_NONCE_BYTES = 12


def _derive_key(secret: str) -> bytes:
    return hashlib.sha256(secret.encode("utf-8")).digest()


def encrypt_pii(value: str, *, key: str) -> str:
    """AES-256-GCM 加密，输出 base64(nonce + ciphertext)。"""
    nonce = os.urandom(_NONCE_BYTES)
    ciphertext = AESGCM(_derive_key(key)).encrypt(nonce, value.encode("utf-8"), None)
    return base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")


def decrypt_pii(token: str, *, key: str) -> str:
    raw = base64.urlsafe_b64decode(token.encode("ascii"))
    nonce, ciphertext = raw[:_NONCE_BYTES], raw[_NONCE_BYTES:]
    return AESGCM(_derive_key(key)).decrypt(nonce, ciphertext, None).decode("utf-8")


def phone_lookup_hash(phone: str, *, key: str) -> str:
    """手机号不可逆索引：支持等值查询，不暴露明文。"""
    normalized = "".join(ch for ch in phone if ch.isdigit())
    return hmac.new(_derive_key(key), normalized.encode("utf-8"), hashlib.sha256).hexdigest()


def mask_phone(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) < 7:
        return "***"
    return f"{digits[:3]}****{digits[-4:]}"

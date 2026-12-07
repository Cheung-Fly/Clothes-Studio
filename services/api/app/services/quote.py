from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode

QUOTE_TTL_SECONDS = 600


def _key(settings: Settings) -> bytes:
    return hmac.new(settings.jwt_secret.encode("utf-8"), b"quote-token", hashlib.sha256).digest()


def sign_quote(payload: dict[str, Any], settings: Settings) -> str:
    data = {**payload, "exp": int(time.time()) + QUOTE_TTL_SECONDS}
    raw = json.dumps(data, separators=(",", ":"), sort_keys=True).encode("utf-8")
    body = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    signature = hmac.new(_key(settings), body.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{body}.{signature}"


def verify_quote(token: str, settings: Settings) -> dict[str, Any]:
    try:
        body, signature = token.split(".", 1)
    except ValueError as exc:
        raise DomainError(ErrorCode.QUOTE_EXPIRED, "报价已失效，请重新试算") from exc

    expected = hmac.new(_key(settings), body.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise DomainError(ErrorCode.QUOTE_EXPIRED, "报价已失效，请重新试算")

    padding = "=" * (-len(body) % 4)
    try:
        payload: dict[str, Any] = json.loads(
            base64.urlsafe_b64decode(body + padding).decode("utf-8")
        )
    except (ValueError, json.JSONDecodeError) as exc:
        raise DomainError(ErrorCode.QUOTE_EXPIRED, "报价已失效，请重新试算") from exc

    if int(payload.get("exp", 0)) < int(time.time()):
        raise DomainError(ErrorCode.QUOTE_EXPIRED, "报价已过期，请重新试算")
    return payload

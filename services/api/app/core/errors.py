from __future__ import annotations

from enum import IntEnum
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = structlog.get_logger(__name__)


class ErrorCode(IntEnum):
    """对外错误码：前三位为 HTTP 状态，后两位为业务序号。"""

    OK = 0
    INVALID_PARAM = 40001
    UNAUTHORIZED = 40101
    FORBIDDEN = 40301
    DATA_SCOPE_DENIED = 40302
    NOT_FOUND = 40401
    SLOT_FULL = 40901
    STATE_CONFLICT = 40902
    QUOTE_EXPIRED = 40903
    RATE_LIMITED = 42901
    INTERNAL = 50001


_DEFAULT_STATUS: dict[ErrorCode, int] = {
    ErrorCode.INVALID_PARAM: 400,
    ErrorCode.UNAUTHORIZED: 401,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.DATA_SCOPE_DENIED: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.SLOT_FULL: 409,
    ErrorCode.STATE_CONFLICT: 409,
    ErrorCode.QUOTE_EXPIRED: 409,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.INTERNAL: 500,
}


class DomainError(Exception):
    """业务异常：只表达"发生了什么"，由全局处理器翻译为 HTTP 响应。"""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        http_status: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status or _DEFAULT_STATUS.get(code, 400)
        self.details = details or {}


def _trace_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", ""))


def _problem(
    request: Request,
    *,
    status: int,
    code: int,
    title: str,
    detail: str,
    extra: dict[str, Any] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": title,
        "status": status,
        "code": code,
        "detail": detail,
        "trace_id": _trace_id(request),
    }
    if extra:
        body.update(extra)
    return JSONResponse(status_code=status, content=body)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _domain_error(request: Request, exc: DomainError) -> JSONResponse:
        return _problem(
            request,
            status=exc.http_status,
            code=int(exc.code),
            title=exc.code.name,
            detail=exc.message,
            extra={"details": exc.details} if exc.details else None,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return _problem(
            request,
            status=422,
            code=int(ErrorCode.INVALID_PARAM),
            title="INVALID_PARAM",
            detail="请求参数校验失败",
            extra={"errors": exc.errors()},
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("request.unhandled", path=str(request.url.path))
        return _problem(
            request,
            status=500,
            code=int(ErrorCode.INTERNAL),
            title="INTERNAL",
            detail="服务内部错误，请稍后重试",
        )

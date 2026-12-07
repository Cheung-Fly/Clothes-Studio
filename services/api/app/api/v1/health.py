from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.metrics import render_metrics

router = APIRouter(tags=["ops"])


@router.get("/healthz", include_in_schema=False)
async def liveness() -> dict[str, str]:
    """存活探针：只证明进程还能响应，不检查依赖。"""
    return {"status": "ok"}


@router.get("/readyz", include_in_schema=False)
async def readiness(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> JSONResponse:
    """就绪探针：数据库不可用时返回 503，让负载均衡摘除实例。"""
    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(status_code=503, content={"status": "unavailable"})
    return JSONResponse(content={"status": "ready"})


@router.get("/metrics", include_in_schema=False)
async def metrics() -> Response:
    return Response(content=render_metrics(), media_type=CONTENT_TYPE_LATEST)

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(tags=["ops"])


@router.get("/healthz", include_in_schema=False)
async def liveness() -> dict[str, str]:
    """存活探针：只证明进程还能响应，不检查依赖。"""
    return {"status": "ok"}


@router.get("/readyz", include_in_schema=False)
async def readiness() -> dict[str, str]:
    """就绪探针：依赖检查（数据库 / 缓存）在接入基础设施后补充。"""
    return {"status": "ready"}

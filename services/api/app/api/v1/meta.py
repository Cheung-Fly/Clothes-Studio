from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.config import Settings
from app.core.deps import get_app_settings

router = APIRouter(tags=["meta"])


class MetaResponse(BaseModel):
    name: str
    version: str
    env: str


@router.get("/meta")
async def read_meta(settings: Annotated[Settings, Depends(get_app_settings)]) -> MetaResponse:
    return MetaResponse(name=settings.app_name, version=settings.version, env=settings.env)

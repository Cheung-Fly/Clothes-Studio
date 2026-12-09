from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.schemas.tidy import CampusOut
from app.services.tidy import TidyService

router = APIRouter(prefix="/campuses", tags=["campuses"])


@router.get("", response_model=list[CampusOut])
async def search_campuses(
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    q: Annotated[str | None, Query(max_length=64)] = None,
) -> list[CampusOut]:
    return await TidyService(session, settings).search_campuses(q)

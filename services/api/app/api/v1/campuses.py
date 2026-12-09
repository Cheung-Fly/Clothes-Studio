from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.core.errors import DomainError, ErrorCode
from app.models.org import Building, Campus
from app.schemas.tidy import BuildingOut, CampusOut
from app.services.tidy import TidyService

router = APIRouter(prefix="/campuses", tags=["campuses"])


@router.get("", response_model=list[CampusOut])
async def search_campuses(
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    q: Annotated[str | None, Query(max_length=64)] = None,
) -> list[CampusOut]:
    return await TidyService(session, settings).search_campuses(q)


@router.get("/{campus_id}/buildings", response_model=list[BuildingOut])
async def list_buildings(
    campus_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[BuildingOut]:
    campus = await session.get(Campus, campus_id)
    if campus is None or campus.status != "ACTIVE":
        raise DomainError(ErrorCode.NOT_FOUND, "学校不存在")
    rows = (
        await session.execute(
            select(Building).where(Building.campus_id == campus_id).order_by(Building.id)
        )
    ).scalars()
    return [BuildingOut(id=row.id, name=row.name) for row in rows]

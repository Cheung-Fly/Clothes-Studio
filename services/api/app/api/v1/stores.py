from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_principal
from app.core.db import get_session
from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Principal
from app.models.catalog import ServiceItem, SlotCapacity
from app.models.org import Store, StoreBuilding
from app.schemas.review import ReviewListResponse
from app.schemas.store import ServiceOut, SlotOut, StoreDetail, StoreSummary
from app.services.reviews import ReviewService

router = APIRouter(prefix="/stores", tags=["stores"])


@router.get("", response_model=list[StoreSummary])
async def list_stores(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    building_id: Annotated[int | None, Query(gt=0)] = None,
) -> list[StoreSummary]:
    if building_id is not None:
        statement = (
            select(Store, StoreBuilding.distance_m)
            .join(StoreBuilding, StoreBuilding.store_id == Store.id)
            .where(
                Store.campus_id == principal.campus_id,
                Store.status == "ACTIVE",
                StoreBuilding.building_id == building_id,
            )
            .order_by(StoreBuilding.distance_m)
        )
        rows = (await session.execute(statement)).all()
        return [
            StoreSummary(
                id=store.id,
                name=store.name,
                address=store.address,
                distance_m=distance,
                pickup_fee_cents=store.pickup_fee_cents,
                return_fee_cents=store.return_fee_cents,
            )
            for store, distance in rows
        ]

    store_statement = (
        select(Store)
        .where(Store.campus_id == principal.campus_id, Store.status == "ACTIVE")
        .order_by(Store.name)
    )
    stores = (await session.execute(store_statement)).scalars()
    return [
        StoreSummary(
            id=store.id,
            name=store.name,
            address=store.address,
            pickup_fee_cents=store.pickup_fee_cents,
            return_fee_cents=store.return_fee_cents,
        )
        for store in stores
    ]


@router.get("/{store_id}", response_model=StoreDetail)
async def get_store(
    store_id: int,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> StoreDetail:
    store = await session.get(Store, store_id)
    if store is None or store.campus_id != principal.campus_id:
        raise DomainError(ErrorCode.NOT_FOUND, "网点不存在")

    statement = select(ServiceItem).where(
        ServiceItem.store_id == store_id, ServiceItem.status == "ACTIVE"
    )
    services = (await session.execute(statement)).scalars()
    return StoreDetail(
        id=store.id,
        name=store.name,
        address=store.address,
        pickup_fee_cents=store.pickup_fee_cents,
        return_fee_cents=store.return_fee_cents,
        services=[
            ServiceOut(
                id=service.id,
                category=service.category,
                name=service.name,
                unit_type=service.unit_type,
                price_cents=service.price_cents,
            )
            for service in services
        ],
    )


@router.get("/{store_id}/reviews", response_model=ReviewListResponse)
async def list_store_reviews(
    store_id: int,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ReviewListResponse:
    store = await session.get(Store, store_id)
    if store is None or store.campus_id != principal.campus_id:
        raise DomainError(ErrorCode.NOT_FOUND, "网点不存在")
    items, average = await ReviewService(session).list_store_reviews(store_id, limit)
    return ReviewListResponse(items=items, average_rating=average)


@router.get("/{store_id}/slots", response_model=list[SlotOut])
async def list_slots(
    store_id: int,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    leg: Annotated[str, Query(pattern="^(PICKUP|RETURN)$")] = "PICKUP",
    slot_date: Annotated[date | None, Query(alias="date")] = None,
) -> list[SlotOut]:
    store = await session.get(Store, store_id)
    if store is None or store.campus_id != principal.campus_id:
        raise DomainError(ErrorCode.NOT_FOUND, "网点不存在")

    target_date = slot_date or datetime.now(UTC).date()
    statement = (
        select(SlotCapacity)
        .where(
            SlotCapacity.store_id == store_id,
            SlotCapacity.slot_date == target_date,
            SlotCapacity.leg_type == leg,
        )
        .order_by(SlotCapacity.start_time)
    )
    slots = (await session.execute(statement)).scalars()
    return [
        SlotOut(
            id=slot.id,
            slot_date=slot.slot_date.isoformat(),
            start_time=slot.start_time.strftime("%H:%M"),
            leg_type=slot.leg_type,
            capacity=slot.capacity,
            used=slot.used,
            remaining=max(slot.capacity - slot.used, 0),
        )
        for slot in slots
    ]

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_principal, require_roles
from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.domain.identity import Principal, Role
from app.models.catalog import ServiceItem, SlotCapacity
from app.models.org import Store
from app.schemas.admin import (
    ServiceAdminOut,
    ServiceCreate,
    ServiceUpdate,
    SlotAdminOut,
    SlotUpsert,
    StoreAdminOut,
    StoreCreate,
    StoreUpdate,
)
from app.services.admin_catalog import AdminCatalogService

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_roles(Role.ADMIN))],
)


def _service(session: AsyncSession, settings: Settings) -> AdminCatalogService:
    return AdminCatalogService(session, settings)


def _store_out(store: Store) -> StoreAdminOut:
    return StoreAdminOut(
        id=store.id,
        name=store.name,
        address=store.address,
        pickup_fee_cents=store.pickup_fee_cents,
        return_fee_cents=store.return_fee_cents,
        status=store.status,
    )


def _service_out(service: ServiceItem) -> ServiceAdminOut:
    return ServiceAdminOut(
        id=service.id,
        category=service.category,
        name=service.name,
        unit_type=service.unit_type,
        price_cents=service.price_cents,
        status=service.status,
    )


def _slot_out(slot: SlotCapacity) -> SlotAdminOut:
    return SlotAdminOut(
        id=slot.id,
        slot_date=slot.slot_date.isoformat(),
        start_time=slot.start_time.strftime("%H:%M"),
        leg_type=slot.leg_type,
        capacity=slot.capacity,
        used=slot.used,
    )


@router.get("/stores", response_model=list[StoreAdminOut])
async def list_stores(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> list[StoreAdminOut]:
    stores = await _service(session, settings).list_stores(principal)
    return [_store_out(store) for store in stores]


@router.post("/stores", response_model=StoreAdminOut, status_code=status.HTTP_201_CREATED)
async def create_store(
    payload: StoreCreate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> StoreAdminOut:
    store = await _service(session, settings).create_store(principal, payload)
    return _store_out(store)


@router.patch("/stores/{store_id}", response_model=StoreAdminOut)
async def update_store(
    store_id: int,
    payload: StoreUpdate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> StoreAdminOut:
    store = await _service(session, settings).update_store(principal, store_id, payload)
    return _store_out(store)


@router.get("/stores/{store_id}/services", response_model=list[ServiceAdminOut])
async def list_services(
    store_id: int,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> list[ServiceAdminOut]:
    services = await _service(session, settings).list_services(principal, store_id)
    return [_service_out(service) for service in services]


@router.post(
    "/stores/{store_id}/services",
    response_model=ServiceAdminOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_service(
    store_id: int,
    payload: ServiceCreate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> ServiceAdminOut:
    service = await _service(session, settings).create_service(principal, store_id, payload)
    return _service_out(service)


@router.patch("/services/{service_id}", response_model=ServiceAdminOut)
async def update_service(
    service_id: int,
    payload: ServiceUpdate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> ServiceAdminOut:
    service = await _service(session, settings).update_service(principal, service_id, payload)
    return _service_out(service)


@router.get("/stores/{store_id}/slots", response_model=list[SlotAdminOut])
async def list_slots(
    store_id: int,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    slot_date: Annotated[date, Query(alias="date")],
) -> list[SlotAdminOut]:
    slots = await _service(session, settings).list_slots(principal, store_id, slot_date)
    return [_slot_out(slot) for slot in slots]


@router.put("/stores/{store_id}/slots", response_model=SlotAdminOut)
async def upsert_slot(
    store_id: int,
    payload: SlotUpsert,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> SlotAdminOut:
    slot = await _service(session, settings).upsert_slot(principal, store_id, payload)
    return _slot_out(slot)

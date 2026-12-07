from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Principal
from app.models.catalog import ServiceItem, SlotCapacity
from app.models.org import Store
from app.schemas.admin import (
    ServiceCreate,
    ServiceUpdate,
    SlotUpsert,
    StoreCreate,
    StoreUpdate,
)


class AdminCatalogService:
    """管理端配置：网点、服务项、时段容量。仅 ADMIN 可调用。"""

    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings

    # ---------- stores ----------

    async def list_stores(self, principal: Principal) -> list[Store]:
        statement = select(Store).where(Store.campus_id == principal.campus_id).order_by(Store.id)
        return list((await self._session.execute(statement)).scalars())

    async def create_store(self, principal: Principal, payload: StoreCreate) -> Store:
        store = Store(
            campus_id=principal.campus_id,
            name=payload.name,
            address=payload.address,
            pickup_fee_cents=payload.pickup_fee_cents,
            return_fee_cents=payload.return_fee_cents,
            longitude=payload.longitude,
            latitude=payload.latitude,
        )
        self._session.add(store)
        await self._session.commit()
        return store

    async def update_store(
        self, principal: Principal, store_id: int, payload: StoreUpdate
    ) -> Store:
        store = await self._get_store(principal, store_id)
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(store, field, value)
        await self._session.commit()
        return store

    # ---------- services ----------

    async def list_services(self, principal: Principal, store_id: int) -> list[ServiceItem]:
        await self._get_store(principal, store_id)
        statement = (
            select(ServiceItem).where(ServiceItem.store_id == store_id).order_by(ServiceItem.id)
        )
        return list((await self._session.execute(statement)).scalars())

    async def create_service(
        self, principal: Principal, store_id: int, payload: ServiceCreate
    ) -> ServiceItem:
        await self._get_store(principal, store_id)
        service = ServiceItem(
            store_id=store_id,
            category=payload.category,
            name=payload.name,
            unit_type=payload.unit_type,
            price_cents=payload.price_cents,
        )
        self._session.add(service)
        await self._session.commit()
        return service

    async def update_service(
        self, principal: Principal, service_id: int, payload: ServiceUpdate
    ) -> ServiceItem:
        service = await self._session.get(ServiceItem, service_id)
        if service is None:
            raise DomainError(ErrorCode.NOT_FOUND, "服务项不存在")
        store = await self._session.get(Store, service.store_id)
        if store is None or store.campus_id != principal.campus_id:
            raise DomainError(ErrorCode.DATA_SCOPE_DENIED, "无权操作该服务项")

        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(service, field, value)
        await self._session.commit()
        return service

    # ---------- slots ----------

    async def list_slots(
        self, principal: Principal, store_id: int, slot_date: date
    ) -> list[SlotCapacity]:
        await self._get_store(principal, store_id)
        statement = (
            select(SlotCapacity)
            .where(
                SlotCapacity.store_id == store_id,
                SlotCapacity.slot_date == slot_date,
            )
            .order_by(SlotCapacity.leg_type, SlotCapacity.start_time)
        )
        return list((await self._session.execute(statement)).scalars())

    async def upsert_slot(
        self, principal: Principal, store_id: int, payload: SlotUpsert
    ) -> SlotCapacity:
        await self._get_store(principal, store_id)
        statement = select(SlotCapacity).where(
            SlotCapacity.store_id == store_id,
            SlotCapacity.slot_date == payload.slot_date,
            SlotCapacity.start_time == payload.start_time,
            SlotCapacity.leg_type == payload.leg_type,
        )
        slot = (await self._session.execute(statement)).scalar_one_or_none()
        if slot is None:
            slot = SlotCapacity(
                store_id=store_id,
                slot_date=payload.slot_date,
                start_time=payload.start_time,
                leg_type=payload.leg_type,
                capacity=payload.capacity,
            )
            self._session.add(slot)
        else:
            if payload.capacity < slot.used:
                raise DomainError(
                    ErrorCode.INVALID_PARAM,
                    "容量不能小于已占用量",
                    details={"used": slot.used},
                )
            slot.capacity = payload.capacity
        await self._session.commit()
        return slot

    # ---------- internals ----------

    async def _get_store(self, principal: Principal, store_id: int) -> Store:
        store = await self._session.get(Store, store_id)
        if store is None or store.campus_id != principal.campus_id:
            raise DomainError(ErrorCode.NOT_FOUND, "网点不存在")
        return store

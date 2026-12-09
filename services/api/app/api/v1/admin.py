from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_principal, require_roles
from app.core.config import Settings
from app.core.db import get_session
from app.core.deps import get_app_settings
from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Principal, Role
from app.models.catalog import ServiceItem, SlotCapacity
from app.models.coupon import Coupon
from app.models.org import Store
from app.models.refund import Refund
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
from app.schemas.coupon import CouponCreate, CouponOut
from app.schemas.refund import RefundableOrder, RefundCreate, RefundOut
from app.schemas.report import ReportSummary
from app.services.admin_catalog import AdminCatalogService
from app.services.refunds import RefundService
from app.services.reports import ReportService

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


def _coupon_out(coupon: Coupon) -> CouponOut:
    return CouponOut(
        id=coupon.id,
        code=coupon.code,
        name=coupon.name,
        type=coupon.type,
        value=coupon.value,
        min_order_cents=coupon.min_order_cents,
        valid_from=coupon.valid_from,
        valid_to=coupon.valid_to,
        status=coupon.status,
        used_at=coupon.used_at,
    )


@router.get("/coupons", response_model=list[CouponOut])
async def list_coupons(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[CouponOut]:
    statement = select(Coupon).order_by(Coupon.id.desc()).limit(100)
    coupons = (await session.execute(statement)).scalars()
    return [_coupon_out(coupon) for coupon in coupons]


@router.post("/coupons", response_model=CouponOut, status_code=status.HTTP_201_CREATED)
async def create_coupon(
    payload: CouponCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CouponOut:
    if payload.valid_to <= payload.valid_from:
        raise DomainError(ErrorCode.INVALID_PARAM, "结束时间必须晚于开始时间")
    if payload.type == "PERCENT" and not 1 <= payload.value <= 100:
        raise DomainError(ErrorCode.INVALID_PARAM, "折扣比例必须在 1-100 之间")

    code = payload.code.strip().upper()
    existing = (
        await session.execute(select(Coupon).where(Coupon.code == code))
    ).scalar_one_or_none()
    if existing is not None:
        raise DomainError(ErrorCode.STATE_CONFLICT, "优惠券码已存在")

    coupon = Coupon(
        code=code,
        name=payload.name,
        type=payload.type,
        value=payload.value,
        min_order_cents=payload.min_order_cents,
        valid_from=payload.valid_from,
        valid_to=payload.valid_to,
    )
    session.add(coupon)
    await session.commit()
    return _coupon_out(coupon)


def _range(from_date: date | None, to_date: date | None) -> tuple[date, date]:
    end = to_date or date.today()
    start = from_date or end - timedelta(days=6)
    return start, end


@router.get("/reports/summary", response_model=ReportSummary)
async def report_summary(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    from_date: Annotated[date | None, Query(alias="from")] = None,
    to_date: Annotated[date | None, Query(alias="to")] = None,
) -> ReportSummary:
    start, end = _range(from_date, to_date)
    return await ReportService(session).summary(principal, start, end)


@router.get("/reports/orders.csv")
async def report_orders_csv(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    from_date: Annotated[date | None, Query(alias="from")] = None,
    to_date: Annotated[date | None, Query(alias="to")] = None,
) -> Response:
    start, end = _range(from_date, to_date)
    content = await ReportService(session).orders_csv(principal, start, end)
    filename = f"orders-{start.isoformat()}-{end.isoformat()}.csv"
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _refund_out(refund: Refund) -> RefundOut:
    return RefundOut(
        id=refund.id,
        order_no=refund.order_no,
        amount_cents=refund.amount_cents,
        reason=refund.reason,
        status=refund.status,
        created_at=refund.created_at,
    )


@router.get("/refunds/pending", response_model=list[RefundableOrder])
async def list_pending_refunds(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> list[RefundableOrder]:
    orders = await RefundService(session, settings).pending_orders(principal)
    return [
        RefundableOrder(
            order_no=order.order_no,
            total_cents=order.total_cents,
            status=order.status,
            created_at=order.created_at,
        )
        for order in orders
    ]


@router.get("/refunds", response_model=list[RefundOut])
async def list_refunds(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> list[RefundOut]:
    refunds = await RefundService(session, settings).list(principal)
    return [_refund_out(refund) for refund in refunds]


@router.post("/orders/{order_no}/refund", response_model=RefundOut)
async def create_refund(
    order_no: str,
    payload: RefundCreate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> RefundOut:
    refund = await RefundService(session, settings).create(principal, order_no, payload.reason)
    return _refund_out(refund)

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import admin, auth, meta, notifications, orders, payments, staff, stores

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(stores.router)
api_router.include_router(orders.router)
api_router.include_router(staff.router)
api_router.include_router(admin.router)
api_router.include_router(notifications.router)
api_router.include_router(payments.router)
api_router.include_router(meta.router)

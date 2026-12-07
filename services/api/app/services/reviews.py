from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Principal, Role
from app.domain.order.status import OrderStatus
from app.models.feedback import Review
from app.models.order import Order
from app.schemas.review import ReviewCreate, ReviewOut


def _to_out(review: Review) -> ReviewOut:
    return ReviewOut(
        id=review.id,
        order_no=review.order_no,
        rating=review.rating,
        tags=[tag for tag in (review.tags or "").split(",") if tag],
        content=review.content,
        created_at=review.created_at,
    )


class ReviewService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, principal: Principal, order_no: str, payload: ReviewCreate) -> ReviewOut:
        if principal.role is not Role.STUDENT:
            raise DomainError(ErrorCode.FORBIDDEN, "仅学生可评价订单")

        statement = select(Order).where(Order.order_no == order_no).with_for_update()
        order = (await self._session.execute(statement)).scalar_one_or_none()
        if order is None:
            raise DomainError(ErrorCode.NOT_FOUND, "订单不存在")
        if order.user_id != principal.user_id:
            raise DomainError(ErrorCode.DATA_SCOPE_DENIED, "无权评价该订单")
        if order.status != OrderStatus.COMPLETED.value:
            raise DomainError(ErrorCode.STATE_CONFLICT, "订单完成后才能评价")
        if order.reviewed_at is not None:
            raise DomainError(ErrorCode.STATE_CONFLICT, "该订单已评价")

        review = Review(
            order_id=order.id,
            order_no=order.order_no,
            user_id=order.user_id,
            store_id=order.store_id,
            rating=payload.rating,
            tags=",".join(payload.tags) or None,
            content=payload.content,
        )
        self._session.add(review)
        order.reviewed_at = datetime.now(UTC)
        await self._session.commit()
        return _to_out(review)

    async def list_store_reviews(
        self, store_id: int, limit: int = 20
    ) -> tuple[list[ReviewOut], float | None]:
        statement = (
            select(Review)
            .where(Review.store_id == store_id)
            .order_by(Review.id.desc())
            .limit(limit)
        )
        reviews = list((await self._session.execute(statement)).scalars())
        average = await self._session.scalar(
            select(func.avg(Review.rating)).where(Review.store_id == store_id)
        )
        return [_to_out(review) for review in reviews], (
            round(float(average), 2) if average is not None else None
        )

    async def list_staff_reviews(
        self, principal: Principal, rating_max: int, limit: int = 50
    ) -> list[ReviewOut]:
        if principal.store_id is None:
            raise DomainError(ErrorCode.FORBIDDEN, "账号未绑定网点")
        statement = (
            select(Review)
            .where(Review.store_id == principal.store_id, Review.rating <= rating_max)
            .order_by(Review.id.desc())
            .limit(limit)
        )
        reviews = (await self._session.execute(statement)).scalars()
        return [_to_out(review) for review in reviews]

from __future__ import annotations

import secrets
from datetime import UTC, datetime

from fastapi import UploadFile
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DomainError, ErrorCode
from app.domain.identity import Principal, Role
from app.domain.tidy.status import TidyAction, TidyStatus, next_status
from app.models.identity import User
from app.models.org import Building, Campus
from app.models.tidy import MerchantProfile, TidyMessage, TidyTask
from app.schemas.tidy import (
    CampusOut,
    MerchantApplyOut,
    MerchantPublicOut,
    TidyMessageOut,
    TidyTaskCreate,
    TidyTaskOut,
)
from app.services.merchant_license import save_merchant_license


def _task_no() -> str:
    return f"TD{datetime.now(UTC):%Y%m%d%H%M%S}{secrets.token_hex(3).upper()}"


class TidyService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings

    # ---------- campus ----------

    async def search_campuses(self, keyword: str | None, limit: int = 20) -> list[CampusOut]:
        statement = select(Campus).where(Campus.status == "ACTIVE")
        if keyword:
            statement = statement.where(Campus.name.ilike(f"%{keyword.strip()}%"))
        statement = statement.order_by(Campus.id).limit(limit)
        rows = (await self._session.execute(statement)).scalars()
        return [CampusOut(id=row.id, code=row.code, name=row.name) for row in rows]

    async def switch_campus(self, principal: Principal, campus_id: int) -> CampusOut:
        if principal.role is not Role.STUDENT:
            raise DomainError(ErrorCode.FORBIDDEN, "仅学生可以切换校区")
        campus = await self._session.get(Campus, campus_id)
        if campus is None or campus.status != "ACTIVE":
            raise DomainError(ErrorCode.NOT_FOUND, "学校不存在")
        user = await self._session.get(User, principal.user_id)
        if user is None:
            raise DomainError(ErrorCode.NOT_FOUND, "账号不存在")
        user.campus_id = campus_id
        await self._session.commit()
        return CampusOut(id=campus.id, code=campus.code, name=campus.name)

    # ---------- tasks ----------

    async def create(self, principal: Principal, payload: TidyTaskCreate) -> TidyTaskOut:
        if principal.role is not Role.STUDENT:
            raise DomainError(ErrorCode.FORBIDDEN, "仅学生可以发布内务需求")
        if payload.building_id is not None:
            building = await self._session.get(Building, payload.building_id)
            if building is None or building.campus_id != principal.campus_id:
                raise DomainError(ErrorCode.INVALID_PARAM, "宿舍楼不属于当前校区")

        status = TidyStatus.PUBLISHED
        source = "PLAZA"
        taker_user_id: int | None = None
        accepted_at: datetime | None = None

        if payload.merchant_user_id is not None:
            merchant = await self._approved_merchant(payload.merchant_user_id)
            if merchant.campus_id != principal.campus_id:
                raise DomainError(ErrorCode.INVALID_PARAM, "商家不属于当前校区")
            status = TidyStatus.ACCEPTED
            source = "DIRECT"
            taker_user_id = merchant.user_id
            accepted_at = datetime.now(UTC)

        task = TidyTask(
            task_no=_task_no(),
            campus_id=principal.campus_id,
            publisher_id=principal.user_id,
            taker_user_id=taker_user_id,
            source=source,
            title=payload.title.strip(),
            description=payload.description.strip(),
            requirements=(payload.requirements or "").strip() or None,
            amount_cents=payload.amount_cents,
            building_id=payload.building_id,
            room=(payload.room or "").strip() or None,
            scheduled_at=payload.scheduled_at,
            status=status.value,
            accepted_at=accepted_at,
        )
        self._session.add(task)
        await self._session.commit()
        return await self._out(task, principal)

    async def plaza(
        self,
        principal: Principal,
        building_id: int | None,
        keyword: str | None,
        limit: int = 50,
    ) -> list[TidyTaskOut]:
        if principal.role not in (Role.STUDENT, Role.MERCHANT):
            raise DomainError(ErrorCode.FORBIDDEN, "仅学生或商家可以进入接单广场")
        statement = select(TidyTask).where(
            TidyTask.campus_id == principal.campus_id,
            TidyTask.status == TidyStatus.PUBLISHED.value,
            TidyTask.publisher_id != principal.user_id,
        )
        if building_id is not None:
            statement = statement.where(TidyTask.building_id == building_id)
        if keyword:
            like = f"%{keyword.strip()}%"
            statement = statement.where(
                TidyTask.title.ilike(like) | TidyTask.description.ilike(like)
            )
        statement = statement.order_by(TidyTask.id.desc()).limit(limit)
        tasks = list((await self._session.execute(statement)).scalars())
        return [await self._out(task, principal) for task in tasks]

    async def mine(self, principal: Principal) -> tuple[list[TidyTaskOut], list[TidyTaskOut]]:
        published_stmt = (
            select(TidyTask)
            .where(TidyTask.publisher_id == principal.user_id)
            .order_by(TidyTask.id.desc())
            .limit(50)
        )
        taken_stmt = (
            select(TidyTask)
            .where(TidyTask.taker_user_id == principal.user_id)
            .order_by(TidyTask.id.desc())
            .limit(50)
        )
        published = list((await self._session.execute(published_stmt)).scalars())
        taken = list((await self._session.execute(taken_stmt)).scalars())
        return (
            [await self._out(task, principal) for task in published],
            [await self._out(task, principal) for task in taken],
        )

    async def get(self, principal: Principal, task_no: str) -> TidyTaskOut:
        task = await self._load(task_no)
        if task.campus_id != principal.campus_id:
            raise DomainError(ErrorCode.NOT_FOUND, "需求不存在")
        is_participant = principal.user_id in (task.publisher_id, task.taker_user_id)
        if not is_participant and task.status != TidyStatus.PUBLISHED.value:
            raise DomainError(ErrorCode.NOT_FOUND, "需求不存在")
        return await self._out(task, principal)

    async def accept(self, principal: Principal, task_no: str) -> TidyTaskOut:
        task = await self._load(task_no, for_update=True)
        if task.campus_id != principal.campus_id:
            raise DomainError(ErrorCode.NOT_FOUND, "需求不存在")
        if task.status != TidyStatus.PUBLISHED.value:
            raise DomainError(ErrorCode.STATE_CONFLICT, "该需求已被接单或已取消")
        if task.publisher_id == principal.user_id:
            raise DomainError(ErrorCode.FORBIDDEN, "不能接自己发布的需求")

        if principal.role is Role.MERCHANT:
            merchant = await self._my_merchant(principal)
            if merchant.status != "APPROVED":
                raise DomainError(ErrorCode.FORBIDDEN, "商家资质尚未审核通过")
        elif principal.role is not Role.STUDENT:
            raise DomainError(ErrorCode.FORBIDDEN, "仅学生或商家可以接单")

        target = next_status(TidyStatus(task.status), TidyAction.ACCEPT)
        result = await self._session.execute(
            update(TidyTask)
            .where(TidyTask.id == task.id, TidyTask.status == task.status)
            .values(
                status=target.value,
                taker_user_id=principal.user_id,
                accepted_at=datetime.now(UTC),
            )
        )
        if getattr(result, "rowcount", 0) == 0:
            raise DomainError(ErrorCode.STATE_CONFLICT, "手慢了，该需求已被接单")
        await self._session.commit()
        task.status = target.value
        task.taker_user_id = principal.user_id
        return await self._out(task, principal)

    async def transition(
        self, principal: Principal, task_no: str, action: TidyAction
    ) -> TidyTaskOut:
        task = await self._load(task_no, for_update=True)
        if task.campus_id != principal.campus_id:
            raise DomainError(ErrorCode.NOT_FOUND, "需求不存在")

        if action in (TidyAction.START, TidyAction.SUBMIT):
            if task.taker_user_id != principal.user_id:
                raise DomainError(ErrorCode.FORBIDDEN, "只有接单人可以操作")
        elif action is TidyAction.CONFIRM:
            if task.publisher_id != principal.user_id:
                raise DomainError(ErrorCode.FORBIDDEN, "只有发布人可以确认完成")
        elif action is TidyAction.CANCEL and task.publisher_id != principal.user_id:
            raise DomainError(ErrorCode.FORBIDDEN, "只有发布人可以取消")

        target = next_status(TidyStatus(task.status), action)
        values: dict[str, object] = {"status": target.value}
        if target is TidyStatus.COMPLETED:
            values["completed_at"] = datetime.now(UTC)
        result = await self._session.execute(
            update(TidyTask)
            .where(TidyTask.id == task.id, TidyTask.status == task.status)
            .values(**values)
        )
        if getattr(result, "rowcount", 0) == 0:
            raise DomainError(ErrorCode.STATE_CONFLICT, "状态已变化，请刷新后重试")
        await self._session.commit()
        task.status = target.value
        return await self._out(task, principal)

    # ---------- chat ----------

    async def send_message(
        self, principal: Principal, task_no: str, content: str
    ) -> TidyMessageOut:
        task = await self._load(task_no)
        self._assert_participant(task, principal)
        message = TidyMessage(task_id=task.id, sender_id=principal.user_id, content=content.strip())
        self._session.add(message)
        await self._session.commit()
        name = await self._user_name(principal.user_id)
        return TidyMessageOut(
            id=message.id,
            sender_id=principal.user_id,
            sender_name=name,
            content=message.content,
            created_at=message.created_at,
        )

    async def messages(
        self, principal: Principal, task_no: str, after_id: int | None
    ) -> list[TidyMessageOut]:
        task = await self._load(task_no)
        self._assert_participant(task, principal)
        statement = select(TidyMessage).where(TidyMessage.task_id == task.id)
        if after_id is not None:
            statement = statement.where(TidyMessage.id > after_id)
        statement = statement.order_by(TidyMessage.id).limit(100)
        rows = list((await self._session.execute(statement)).scalars())

        names: dict[int, str] = {}
        result: list[TidyMessageOut] = []
        for row in rows:
            if row.sender_id not in names:
                names[row.sender_id] = await self._user_name(row.sender_id)
            result.append(
                TidyMessageOut(
                    id=row.id,
                    sender_id=row.sender_id,
                    sender_name=names[row.sender_id],
                    content=row.content,
                    created_at=row.created_at,
                )
            )
        return result

    # ---------- merchants ----------

    async def apply_merchant(
        self,
        principal: Principal,
        *,
        business_name: str,
        contact_name: str,
        contact_phone: str,
        license_no: str,
        description: str | None,
        base_price_cents: int,
        license_upload: UploadFile | None,
    ) -> MerchantApplyOut:
        if principal.role is not Role.STUDENT:
            raise DomainError(ErrorCode.FORBIDDEN, "仅学生账号可以提交商家入驻申请")

        existing = (
            await self._session.execute(
                select(MerchantProfile).where(MerchantProfile.user_id == principal.user_id)
            )
        ).scalar_one_or_none()
        if existing is not None and existing.status == "APPROVED":
            raise DomainError(ErrorCode.STATE_CONFLICT, "已是认证商家")
        if existing is not None and existing.status == "PENDING":
            raise DomainError(ErrorCode.STATE_CONFLICT, "资质正在审核中")

        license_path: str | None = None
        if license_upload is not None:
            license_path = await save_merchant_license(
                self._settings, principal.user_id, license_upload
            )
        if existing is None and license_path is None:
            raise DomainError(ErrorCode.INVALID_PARAM, "请上传营业执照或资质图片")
        if existing is not None and license_path is None:
            license_path = existing.license_path
        if license_path is None:
            raise DomainError(ErrorCode.INVALID_PARAM, "请上传营业执照或资质图片")

        if existing is None:
            merchant = MerchantProfile(
                user_id=principal.user_id,
                campus_id=principal.campus_id,
                business_name=business_name.strip(),
                contact_name=contact_name.strip(),
                contact_phone=contact_phone.strip(),
                license_no=license_no.strip(),
                license_path=license_path,
                description=(description or "").strip() or None,
                base_price_cents=base_price_cents,
                status="PENDING",
            )
            self._session.add(merchant)
        else:
            existing.campus_id = principal.campus_id
            existing.business_name = business_name.strip()
            existing.contact_name = contact_name.strip()
            existing.contact_phone = contact_phone.strip()
            existing.license_no = license_no.strip()
            existing.license_path = license_path
            existing.description = (description or "").strip() or None
            existing.base_price_cents = base_price_cents
            existing.status = "PENDING"
            existing.review_note = None
            merchant = existing

        await self._session.commit()
        return self.merchant_out(merchant)

    async def my_merchant(self, principal: Principal) -> MerchantProfile:
        return await self._my_merchant(principal)

    async def approved_merchants(self, principal: Principal) -> list[MerchantPublicOut]:
        statement = (
            select(MerchantProfile)
            .where(
                MerchantProfile.campus_id == principal.campus_id,
                MerchantProfile.status == "APPROVED",
            )
            .order_by(MerchantProfile.base_price_cents)
            .limit(50)
        )
        rows = (await self._session.execute(statement)).scalars()
        return [
            MerchantPublicOut(
                user_id=row.user_id,
                business_name=row.business_name,
                description=row.description,
                base_price_cents=row.base_price_cents,
                contact_name=row.contact_name,
            )
            for row in rows
        ]

    async def admin_merchants(
        self, principal: Principal, status: str | None
    ) -> list[MerchantProfile]:
        if principal.role is not Role.ADMIN:
            raise DomainError(ErrorCode.FORBIDDEN, "无权访问")
        statement = select(MerchantProfile).where(MerchantProfile.campus_id == principal.campus_id)
        if status:
            statement = statement.where(MerchantProfile.status == status)
        statement = statement.order_by(MerchantProfile.id.desc()).limit(100)
        return list((await self._session.execute(statement)).scalars())

    async def admin_merchant(self, principal: Principal, merchant_id: int) -> MerchantProfile:
        if principal.role is not Role.ADMIN:
            raise DomainError(ErrorCode.FORBIDDEN, "无权访问")
        merchant = await self._session.get(MerchantProfile, merchant_id)
        if merchant is None or merchant.campus_id != principal.campus_id:
            raise DomainError(ErrorCode.NOT_FOUND, "商家申请不存在")
        return merchant

    async def review_merchant(
        self,
        principal: Principal,
        merchant_id: int,
        approve: bool,
        note: str | None,
    ) -> MerchantProfile:
        if principal.role is not Role.ADMIN:
            raise DomainError(ErrorCode.FORBIDDEN, "无权审核")
        merchant = await self._session.get(MerchantProfile, merchant_id)
        if merchant is None or merchant.campus_id != principal.campus_id:
            raise DomainError(ErrorCode.NOT_FOUND, "商家申请不存在")
        if merchant.status != "PENDING":
            raise DomainError(ErrorCode.STATE_CONFLICT, "该申请已处理")

        merchant.status = "APPROVED" if approve else "REJECTED"
        merchant.review_note = note
        merchant.reviewed_by = principal.user_id
        merchant.reviewed_at = datetime.now(UTC)
        if approve:
            user = await self._session.get(User, merchant.user_id)
            if user is not None:
                user.role = Role.MERCHANT.value
        await self._session.commit()
        return merchant

    # ---------- internals ----------

    async def _load(self, task_no: str, for_update: bool = False) -> TidyTask:
        statement = select(TidyTask).where(TidyTask.task_no == task_no)
        if for_update:
            statement = statement.with_for_update()
        task = (await self._session.execute(statement)).scalar_one_or_none()
        if task is None:
            raise DomainError(ErrorCode.NOT_FOUND, "需求不存在")
        return task

    async def _approved_merchant(self, user_id: int) -> MerchantProfile:
        merchant = (
            await self._session.execute(
                select(MerchantProfile).where(MerchantProfile.user_id == user_id)
            )
        ).scalar_one_or_none()
        if merchant is None or merchant.status != "APPROVED":
            raise DomainError(ErrorCode.INVALID_PARAM, "商家不存在或未通过审核")
        return merchant

    async def _my_merchant(self, principal: Principal) -> MerchantProfile:
        merchant = (
            await self._session.execute(
                select(MerchantProfile).where(MerchantProfile.user_id == principal.user_id)
            )
        ).scalar_one_or_none()
        if merchant is None:
            raise DomainError(ErrorCode.NOT_FOUND, "还没有提交商家入驻申请")
        return merchant

    async def _user_name(self, user_id: int) -> str:
        user = await self._session.get(User, user_id)
        return user.display_name if user is not None else "用户"

    async def _out(self, task: TidyTask, principal: Principal) -> TidyTaskOut:
        publisher_name = await self._user_name(task.publisher_id)
        taker_name = (
            await self._user_name(task.taker_user_id) if task.taker_user_id is not None else None
        )
        building_name: str | None = None
        if task.building_id is not None:
            building = await self._session.get(Building, task.building_id)
            building_name = building.name if building is not None else None

        is_publisher = task.publisher_id == principal.user_id
        is_taker = task.taker_user_id == principal.user_id
        can_accept = (
            task.status == TidyStatus.PUBLISHED.value
            and not is_publisher
            and principal.role in (Role.STUDENT, Role.MERCHANT)
        )
        return TidyTaskOut(
            task_no=task.task_no,
            title=task.title,
            description=task.description,
            requirements=task.requirements,
            amount_cents=task.amount_cents,
            status=task.status,
            source=task.source,
            building_id=task.building_id,
            building_name=building_name,
            room=task.room,
            scheduled_at=task.scheduled_at,
            created_at=task.created_at,
            accepted_at=task.accepted_at,
            completed_at=task.completed_at,
            publisher_id=task.publisher_id,
            publisher_name=publisher_name,
            taker_user_id=task.taker_user_id,
            taker_name=taker_name,
            is_publisher=is_publisher,
            is_taker=is_taker,
            can_accept=can_accept,
            can_chat=task.status != TidyStatus.PUBLISHED.value and (is_publisher or is_taker),
        )

    def _assert_participant(self, task: TidyTask, principal: Principal) -> None:
        if principal.user_id not in (task.publisher_id, task.taker_user_id):
            raise DomainError(ErrorCode.FORBIDDEN, "只有订单双方可以交流")
        if task.taker_user_id is None:
            raise DomainError(ErrorCode.STATE_CONFLICT, "还没有接单人")

    def merchant_out(self, merchant: MerchantProfile) -> MerchantApplyOut:
        return MerchantApplyOut(
            id=merchant.id,
            user_id=merchant.user_id,
            business_name=merchant.business_name,
            contact_name=merchant.contact_name,
            contact_phone=merchant.contact_phone,
            license_no=merchant.license_no,
            description=merchant.description,
            base_price_cents=merchant.base_price_cents,
            status=merchant.status,
            review_note=merchant.review_note,
            created_at=merchant.created_at,
        )

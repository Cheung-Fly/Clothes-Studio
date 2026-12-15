"""unify merchant and student identity

Revision ID: 0009_unify_merchant_role
Revises: 0008_tidy_pay_review_services
Create Date: 2026-12-15
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0009_unify_merchant_role"
down_revision: str | None = "0008_tidy_pay_review_services"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 商家不再是独立账号角色：历史 MERCHANT 账号统一回归学生账号，
    # 商家能力由 merchant_profiles.status == APPROVED 决定。
    op.execute("UPDATE users SET role = 'STUDENT' WHERE role = 'MERCHANT'")


def downgrade() -> None:
    # 无法从学生账号反推出历史商家角色；商家档案仍保留在 merchant_profiles。
    pass

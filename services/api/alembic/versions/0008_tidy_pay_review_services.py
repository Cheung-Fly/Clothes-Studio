"""tidy payments, reviews and merchant services

Revision ID: 0008_tidy_pay_review_services
Revises: 0007_tidy
Create Date: 2026-12-10
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_tidy_pay_review_services"
down_revision: str | None = "0007_tidy"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "merchant_services",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("merchant_user_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("price_cents", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["merchant_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_merchant_services_merchant_user_id", "merchant_services", ["merchant_user_id"])
    op.create_index("ix_merchant_services_status", "merchant_services", ["status"])

    op.add_column("tidy_tasks", sa.Column("merchant_service_id", sa.BigInteger(), nullable=True))
    op.add_column("tidy_tasks", sa.Column("service_name", sa.String(length=64), nullable=True))
    op.add_column("tidy_tasks", sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tidy_tasks", sa.Column("settled_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key(
        "fk_tidy_tasks_merchant_service",
        "tidy_tasks",
        "merchant_services",
        ["merchant_service_id"],
        ["id"],
    )

    op.create_table(
        "tidy_payments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("task_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("trade_no", sa.String(length=64), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["tidy_tasks.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id"),
        sa.UniqueConstraint("trade_no"),
    )
    op.create_index("ix_tidy_payments_task_id", "tidy_payments", ["task_id"])
    op.create_index("ix_tidy_payments_user_id", "tidy_payments", ["user_id"])
    op.create_index("ix_tidy_payments_trade_no", "tidy_payments", ["trade_no"])
    op.create_index("ix_tidy_payments_status", "tidy_payments", ["status"])

    op.create_table(
        "tidy_reviews",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("task_id", sa.BigInteger(), nullable=False),
        sa.Column("task_no", sa.String(length=32), nullable=False),
        sa.Column("reviewer_id", sa.BigInteger(), nullable=False),
        sa.Column("taker_user_id", sa.BigInteger(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("tags", sa.String(length=120), nullable=True),
        sa.Column("content", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["tidy_tasks.id"]),
        sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["taker_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id"),
    )
    op.create_index("ix_tidy_reviews_task_id", "tidy_reviews", ["task_id"])
    op.create_index("ix_tidy_reviews_task_no", "tidy_reviews", ["task_no"])
    op.create_index("ix_tidy_reviews_reviewer_id", "tidy_reviews", ["reviewer_id"])
    op.create_index("ix_tidy_reviews_taker_user_id", "tidy_reviews", ["taker_user_id"])


def downgrade() -> None:
    op.drop_index("ix_tidy_reviews_taker_user_id", table_name="tidy_reviews")
    op.drop_index("ix_tidy_reviews_reviewer_id", table_name="tidy_reviews")
    op.drop_index("ix_tidy_reviews_task_no", table_name="tidy_reviews")
    op.drop_index("ix_tidy_reviews_task_id", table_name="tidy_reviews")
    op.drop_table("tidy_reviews")
    op.drop_index("ix_tidy_payments_status", table_name="tidy_payments")
    op.drop_index("ix_tidy_payments_trade_no", table_name="tidy_payments")
    op.drop_index("ix_tidy_payments_user_id", table_name="tidy_payments")
    op.drop_index("ix_tidy_payments_task_id", table_name="tidy_payments")
    op.drop_table("tidy_payments")
    op.drop_constraint("fk_tidy_tasks_merchant_service", "tidy_tasks", type_="foreignkey")
    op.drop_column("tidy_tasks", "settled_at")
    op.drop_column("tidy_tasks", "paid_at")
    op.drop_column("tidy_tasks", "service_name")
    op.drop_column("tidy_tasks", "merchant_service_id")
    op.drop_index("ix_merchant_services_status", table_name="merchant_services")
    op.drop_index("ix_merchant_services_merchant_user_id", table_name="merchant_services")
    op.drop_table("merchant_services")

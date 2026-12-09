"""tidy tasks, merchants and chat

Revision ID: 0007_tidy
Revises: 0006_refunds
Create Date: 2026-12-09
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_tidy"
down_revision: str | None = "0006_refunds"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "merchant_profiles",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("campus_id", sa.BigInteger(), nullable=False),
        sa.Column("business_name", sa.String(length=64), nullable=False),
        sa.Column("contact_name", sa.String(length=32), nullable=False),
        sa.Column("contact_phone", sa.String(length=32), nullable=False),
        sa.Column("license_no", sa.String(length=64), nullable=False),
        sa.Column("license_path", sa.String(length=255), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("base_price_cents", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("review_note", sa.String(length=200), nullable=True),
        sa.Column("reviewed_by", sa.BigInteger(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["campus_id"], ["campuses.id"]),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_merchant_profiles_user_id", "merchant_profiles", ["user_id"])
    op.create_index("ix_merchant_profiles_campus_id", "merchant_profiles", ["campus_id"])
    op.create_index("ix_merchant_profiles_status", "merchant_profiles", ["status"])

    op.create_table(
        "tidy_tasks",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("public_id", sa.String(length=36), nullable=False),
        sa.Column("task_no", sa.String(length=32), nullable=False),
        sa.Column("campus_id", sa.BigInteger(), nullable=False),
        sa.Column("publisher_id", sa.BigInteger(), nullable=False),
        sa.Column("taker_user_id", sa.BigInteger(), nullable=True),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False),
        sa.Column("requirements", sa.String(length=500), nullable=True),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("building_id", sa.BigInteger(), nullable=True),
        sa.Column("room", sa.String(length=32), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("pay_status", sa.String(length=16), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["campus_id"], ["campuses.id"]),
        sa.ForeignKeyConstraint(["publisher_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["taker_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["building_id"], ["buildings.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_id"),
        sa.UniqueConstraint("task_no"),
    )
    op.create_index("ix_tidy_tasks_public_id", "tidy_tasks", ["public_id"])
    op.create_index("ix_tidy_tasks_task_no", "tidy_tasks", ["task_no"])
    op.create_index("ix_tidy_tasks_campus_id", "tidy_tasks", ["campus_id"])
    op.create_index("ix_tidy_tasks_publisher_id", "tidy_tasks", ["publisher_id"])
    op.create_index("ix_tidy_tasks_taker_user_id", "tidy_tasks", ["taker_user_id"])
    op.create_index("ix_tidy_tasks_building_id", "tidy_tasks", ["building_id"])
    op.create_index("ix_tidy_tasks_status", "tidy_tasks", ["status"])

    op.create_table(
        "tidy_messages",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("task_id", sa.BigInteger(), nullable=False),
        sa.Column("sender_id", sa.BigInteger(), nullable=False),
        sa.Column("content", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["tidy_tasks.id"]),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tidy_messages_task_id", "tidy_messages", ["task_id"])
    op.create_index("ix_tidy_messages_sender_id", "tidy_messages", ["sender_id"])


def downgrade() -> None:
    op.drop_index("ix_tidy_messages_sender_id", table_name="tidy_messages")
    op.drop_index("ix_tidy_messages_task_id", table_name="tidy_messages")
    op.drop_table("tidy_messages")
    op.drop_index("ix_tidy_tasks_status", table_name="tidy_tasks")
    op.drop_index("ix_tidy_tasks_building_id", table_name="tidy_tasks")
    op.drop_index("ix_tidy_tasks_taker_user_id", table_name="tidy_tasks")
    op.drop_index("ix_tidy_tasks_publisher_id", table_name="tidy_tasks")
    op.drop_index("ix_tidy_tasks_campus_id", table_name="tidy_tasks")
    op.drop_index("ix_tidy_tasks_task_no", table_name="tidy_tasks")
    op.drop_index("ix_tidy_tasks_public_id", table_name="tidy_tasks")
    op.drop_table("tidy_tasks")
    op.drop_index("ix_merchant_profiles_status", table_name="merchant_profiles")
    op.drop_index("ix_merchant_profiles_campus_id", table_name="merchant_profiles")
    op.drop_index("ix_merchant_profiles_user_id", table_name="merchant_profiles")
    op.drop_table("merchant_profiles")

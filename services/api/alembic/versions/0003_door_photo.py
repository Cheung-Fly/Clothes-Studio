"""door photo

Revision ID: 0003_door_photo
Revises: 0002_order_idempotency
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_door_photo"
down_revision: str | None = "0002_order_idempotency"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("door_photo_path", sa.String(length=255), nullable=True))
    op.add_column(
        "orders",
        sa.Column("door_marked_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("orders", "door_marked_at")
    op.drop_column("orders", "door_photo_path")

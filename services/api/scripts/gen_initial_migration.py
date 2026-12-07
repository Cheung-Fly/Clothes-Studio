"""Generate the initial Alembic migration from SQLAlchemy metadata.

Compiles PostgreSQL DDL directly from the ORM models (no database needed), so
the first migration stays in sync with the models at authoring time. Run from
services/api:

    python scripts/gen_initial_migration.py
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable
from sqlalchemy.sql.schema import MetaData

from app.models import Base

REVISION = "0001_initial"
TARGET = Path("alembic/versions/0001_initial.py")


def collect_statements(metadata: MetaData) -> list[str]:
    dialect = postgresql.dialect()
    statements: list[str] = []
    for table in metadata.sorted_tables:
        statements.append(str(CreateTable(table).compile(dialect=dialect)).strip())
        for index in sorted(table.indexes, key=lambda item: item.name or ""):
            statements.append(str(CreateIndex(index).compile(dialect=dialect)).strip())
    return statements


def main() -> None:
    tables = list(Base.metadata.sorted_tables)
    statements = collect_statements(Base.metadata)
    drops = [f"DROP TABLE IF EXISTS {table.name}" for table in reversed(tables)]

    upgrade_body = "\n".join(f'    op.execute("""{statement}""")' for statement in statements)
    downgrade_body = "\n".join(f'    op.execute("{drop}")' for drop in drops)

    content = f'''"""initial schema

Revision ID: {REVISION}
Revises:
Create Date: {dt.date.today()}

Generated from SQLAlchemy metadata; do not edit by hand without updating models.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "{REVISION}"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
{upgrade_body}


def downgrade() -> None:
{downgrade_body}
'''
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(content, encoding="utf-8")
    print(f"wrote {TARGET} with {len(statements)} statements")


if __name__ == "__main__":
    main()

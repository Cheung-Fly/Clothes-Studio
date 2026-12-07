"""Daily reconciliation: slot capacity counters vs active orders.

    python scripts/reconcile.py [--date YYYY-MM-DD]

Exit code 0 when consistent, 1 when mismatches are found (for cron alerting).
"""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import date

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.services.reconciliation import ReconciliationService


async def _run(target: date | None) -> int:
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            report = await ReconciliationService(session).run(target)
    finally:
        await engine.dispose()

    print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2))
    return 0 if report.ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="slot capacity reconciliation")
    parser.add_argument("--date", type=date.fromisoformat, default=None)
    args = parser.parse_args()
    return asyncio.run(_run(args.date))


if __name__ == "__main__":
    raise SystemExit(main())

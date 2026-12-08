"""Audit ledger writer (README Sec 4.2) and the fact catalogue offered to the planner."""

import json
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import date
from typing import Any

from retailedge_api.engine.sandbox import FactRef


class AuditWriter:
    """Appends one event per call as retailedge_app. The database assigns sequence, time and
    hash; the tenant context is set per transaction so it cannot leak between requests."""

    def __init__(self, acquire: Callable[[], AbstractAsyncContextManager[Any]]) -> None:
        self.acquire = acquire

    async def __call__(self, event: dict[str, Any]) -> None:
        tenant = event.get("tenant_id")
        async with self.acquire() as conn, conn.transaction():
            await conn.execute(
                "SELECT set_config('app.tenant_id', $1, true)", str(tenant) if tenant else ""
            )
            await conn.execute(
                """INSERT INTO audit_ledger (tenant_id, request_id, actor, event_type, payload)
                   VALUES ($1, $2, $3, $4, $5::jsonb)""",
                tenant,
                event["request_id"],
                event["actor"],
                event["event_type"],
                json.dumps(event["payload"], default=str),
            )


def fact_catalog(conn: Any) -> Callable[[set[str], date], Any]:
    async def catalog(isins: set[str], as_of: date) -> list[FactRef]:
        if not isins:
            return []
        rows = await conn.fetch(
            """SELECT DISTINCT isin, metric, basis, fiscal_period FROM facts_as_of($1)
               WHERE isin = ANY($2::text[]) ORDER BY 1, 2, 3, 4""",
            as_of,
            sorted(isins),
        )
        return [FactRef(*row) for row in rows]

    return catalog

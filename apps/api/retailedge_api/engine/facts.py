"""Point-in-time Gold facts for the sandbox, read as retailedge_app via facts_as_of()."""

from datetime import date
from typing import Any

from retailedge_api.engine.sandbox import Fact, FactRef

_SQL = """
SELECT f.value_crores, f.original_value, d.sha256, f.page, f.x0, f.y0, f.x1, f.y1
FROM facts_as_of($1) f JOIN documents d ON d.id = f.source_document_id
WHERE f.isin = $2 AND f.metric = $3 AND f.basis = $4 AND f.fiscal_period = $5
"""


def _fmt(value: Any) -> str:
    return f"{value:.2f}"


class PostgresFacts:
    def __init__(self, conn: Any) -> None:
        self.conn = conn  # asyncpg connection or pool, connected as retailedge_app

    async def get(self, ref: FactRef, as_of: date) -> Fact | None:
        row = await self.conn.fetchrow(
            _SQL, as_of, ref.isin, ref.metric, ref.basis, ref.fiscal_period
        )
        if row is None:
            return None
        money = row["value_crores"] is not None
        return Fact(
            ref=ref,
            value=row["value_crores"] if money else row["original_value"],
            unit="INR_CRORE" if money else "PERCENT",
            doc_id=row["sha256"],
            page=row["page"],
            bbox=(_fmt(row["x0"]), _fmt(row["y0"]), _fmt(row["x1"]), _fmt(row["y1"])),
        )

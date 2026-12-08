import uuid
from datetime import date

from retailedge_api.audit import AuditWriter, fact_catalog
from test_schema import ISIN, fact, seed, verify


async def test_writer_appends_tenant_scoped_events(db):
    tenant, request = uuid.uuid4(), uuid.uuid4()
    write = AuditWriter(lambda: db.app())
    await write(
        {
            "event_type": "query",
            "request_id": request,
            "tenant_id": tenant,
            "actor": "analyst-1",
            "payload": {"question": "q"},
        }
    )
    await write(
        {
            "event_type": "response",
            "request_id": request,
            "tenant_id": None,
            "actor": "analyst-1",
            "payload": {"status": "answered", "n": 1},
        }
    )
    async with db.owner() as o:
        rows = await o.fetch(
            "SELECT tenant_id, event_type, payload->>'question' FROM audit_ledger ORDER BY seq"
        )
    assert [tuple(r) for r in rows] == [(tenant, "query", "q"), (None, "response", None)]
    assert await verify(db) is None


async def test_catalog_lists_point_in_time_facts_without_values(db):
    doc = await seed(db)
    async with db.owner() as o:
        await fact(o, doc, date(2026, 10, 17), "1", metric="net_profit", fiscal_period="FY2027-Q2")
        await fact(o, doc, date(2026, 11, 1), "2", metric="deposits", fiscal_period="FY2027-Q2")
    async with db.app() as c:
        refs = await fact_catalog(c)({ISIN}, date(2026, 10, 20))
    assert [(r.metric, r.fiscal_period) for r in refs] == [("net_profit", "FY2027-Q2")]

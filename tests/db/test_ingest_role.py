"""retailedge_ingest: writes public filings and facts, nothing else (migration 0002)."""

import asyncio
from datetime import date

import pytest
from alembic import command
from test_schema import (
    BLOCKED,
    DENIED,
    ISIN,
    OBJECTS,
    A,
    audit,
    chunk,
    company,
    document,
    fact,
    private_docs,
)


async def ingested(db):
    async with db.ingest() as i:
        await company(i)
        doc = await document(i)
        await chunk(i, doc)
        await fact(i, doc, date(2025, 1, 20), "100")
        return doc


async def test_ingest_writes_public_filing_end_to_end(db):
    await ingested(db)
    async with db.app(A) as c:
        assert await c.fetchval("SELECT count(*) FROM chunks WHERE tenant_id IS NULL") == 1
        assert await c.fetchval("SELECT count(*) FROM facts_as_of('2025-02-01')") == 1


async def test_ingest_rerun_is_skipped_without_update_rights(db):
    await ingested(db)
    async with db.ingest() as i:
        await i.execute(
            """INSERT INTO documents
               (isin, exchange, fiscal_year, doc_type, sha256, s3_key, published_on)
               VALUES ($1, 'NSE', 'FY2025', 'results', $2, 'x.pdf', '2025-01-20')
               ON CONFLICT (tenant_key, sha256) DO NOTHING""",
            ISIN,
            "a" * 64,
        )
        assert await i.fetchval("SELECT count(*) FROM documents") == 1


async def test_ingest_cannot_see_private_rows(db):
    await private_docs(db)
    async with db.ingest() as i:
        assert await i.fetchval("SELECT count(*) FROM documents WHERE tenant_id IS NOT NULL") == 0
        assert await i.fetchval("SELECT count(*) FROM chunks WHERE tenant_id IS NOT NULL") == 0


async def test_ingest_ignores_tenant_context(db):
    await private_docs(db)
    async with db.ingest() as i:
        await i.execute("SELECT set_config('app.tenant_id', $1, false)", str(A))
        assert await i.fetchval("SELECT count(*) FROM documents WHERE tenant_id IS NOT NULL") == 0


async def test_ingest_cannot_write_private_document(db):
    async with db.owner() as o:
        await company(o)
    async with db.ingest() as i:
        # No RETURNING: the read policy alone would reject that and hide a missing write policy.
        with pytest.raises(DENIED, match="row-level security"):
            await i.execute(
                """INSERT INTO documents
                   (tenant_id, isin, exchange, fiscal_year, doc_type, sha256, s3_key, published_on)
                   VALUES ($1, $2, 'NSE', 'FY2025', 'results', $3, 'x.pdf', '2025-01-20')""",
                A,
                ISIN,
                "b" * 64,
            )


async def test_ingest_cannot_write_private_chunk(db):
    doc = await ingested(db)
    async with db.ingest() as i:
        with pytest.raises(DENIED):
            await chunk(i, doc, A, seq=1)


async def test_ingest_can_close_a_ticker_period_but_not_rewrite_it(db):
    async with db.ingest() as i:
        await company(i)
        await i.execute(
            """INSERT INTO ticker_history (isin, exchange, symbol, valid_from)
               VALUES ($1, 'NSE', 'HDFCBANK', '2020-01-01')""",
            ISIN,
        )
        await i.execute("UPDATE ticker_history SET valid_to = '2026-01-01'")
        with pytest.raises(DENIED):
            await i.execute("UPDATE ticker_history SET symbol = 'X'")


async def test_ingest_can_correct_company_name(db):
    async with db.ingest() as i:
        await company(i)
        await i.execute("UPDATE companies SET name = 'HDFC Bank Limited', sector = 'Banks'")
        with pytest.raises(DENIED):
            await i.execute("UPDATE companies SET isin = 'INE040A01026'")


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE documents SET s3_key = 'x'",
        "DELETE FROM documents",
        "UPDATE chunks SET content = 'x'",
        "DELETE FROM chunks",
        "UPDATE financial_facts SET value_crores = 1",
        "DELETE FROM financial_facts",
        "TRUNCATE financial_facts",
        "DELETE FROM companies",
        "DELETE FROM ticker_history",
        "DELETE FROM corporate_actions",
        "SELECT * FROM audit_ledger",
        "SELECT * FROM audit_chain_head",
        "SELECT audit_verify()",
        "INSERT INTO audit_ledger (request_id, actor, event_type, payload)"
        " VALUES (gen_random_uuid(), 'x', 'query', '{}')",
        "CREATE TABLE x (i int)",
        "SET ROLE retailedge_owner",
        "SET ROLE retailedge_app",
        "ALTER TABLE documents DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE financial_facts DISABLE TRIGGER ALL",
        "DROP POLICY ingest_read ON documents",
    ],
)
async def test_ingest_cannot(db, sql):
    await ingested(db)
    async with db.ingest() as i:
        with pytest.raises(DENIED):
            await i.execute(sql)


async def test_owner_triggers_still_apply_to_ingested_facts(db):
    await ingested(db)
    async with db.owner() as o:
        with pytest.raises(BLOCKED):
            await o.execute("DELETE FROM financial_facts")


async def test_ingest_can_execute_only_facts_as_of(db):
    async with db.ingest() as i:
        rows = await i.fetch(
            """SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
               WHERE n.nspname = 'public' AND has_function_privilege(p.oid, 'EXECUTE')
               AND NOT EXISTS (SELECT 1 FROM pg_depend d
                               WHERE d.objid = p.oid AND d.deptype = 'e')"""
        )
    assert {r[0] for r in rows} == {"facts_as_of"}


async def test_app_still_cannot_write_public_rows(db):
    await ingested(db)
    async with db.app(A) as c:
        with pytest.raises(DENIED):
            await document(c, None, "f" * 64)


async def test_ingest_role_is_not_privileged(db):
    async with db.superuser() as su:
        row = await su.fetchrow(
            """SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb,
                      pg_has_role('retailedge_ingest', 'retailedge_owner', 'MEMBER') AS owner,
                      pg_has_role('retailedge_ingest', 'retailedge_app', 'MEMBER') AS app
               FROM pg_roles WHERE rolname = 'retailedge_ingest'"""
        )
    assert not any(row.values())


async def test_0002_down_removes_ingest_access_and_up_restores_it(empty_db):
    cfg = empty_db.alembic()
    await asyncio.to_thread(command.upgrade, cfg, "head")
    await asyncio.to_thread(command.downgrade, cfg, "0001")
    async with empty_db.owner() as o:
        assert await o.fetchval(OBJECTS) > 60
        assert not await o.fetchval(
            """SELECT has_table_privilege('retailedge_ingest', 'documents', 'INSERT')
                   OR has_table_privilege('retailedge_ingest', 'financial_facts', 'SELECT')
                   OR has_schema_privilege('retailedge_ingest', 'public', 'USAGE')"""
        )
        assert (
            await o.fetchval(
                "SELECT count(*) FROM pg_policies WHERE 'retailedge_ingest' = ANY(roles)"
            )
            == 0
        )
    await asyncio.to_thread(command.upgrade, cfg, "head")
    async with empty_db.owner() as o:
        assert await o.fetchval(
            "SELECT has_table_privilege('retailedge_ingest', 'documents', 'INSERT')"
        )


async def test_audit_writes_unaffected(db):
    await ingested(db)
    async with db.app(A) as c:
        await audit(c, A)

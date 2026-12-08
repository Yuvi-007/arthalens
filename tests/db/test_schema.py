import asyncio
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import asyncpg
import pytest
from alembic import command

ISIN = "INE040A01034"
A, B = uuid.uuid4(), uuid.uuid4()

DENIED = asyncpg.InsufficientPrivilegeError
CHECK = asyncpg.CheckViolationError
BLOCKED = asyncpg.RaiseError


async def company(conn, isin=ISIN):
    await conn.execute("INSERT INTO companies (isin, name) VALUES ($1, 'HDFC Bank')", isin)


async def document(conn, tenant=None, sha="a" * 64):
    # No RETURNING shortcut: policies must allow the writer to see its own row.
    return await conn.fetchval(
        """INSERT INTO documents
           (tenant_id, isin, exchange, fiscal_year, doc_type, sha256, s3_key, published_on)
           VALUES ($1, $2, 'NSE', 'FY2025', 'results', $3, $3 || '.pdf', '2025-01-20')
           RETURNING id""",
        tenant,
        ISIN,
        sha,
    )


async def chunk(conn, doc, tenant=None, seq=0, box=(1, 1, 9, 9)):
    await conn.execute(
        """INSERT INTO chunks (document_id, tenant_id, seq, page, x0, y0, x1, y1, content)
           VALUES ($1, $2, $3, 14, $4, $5, $6, $7, 'text')""",
        doc,
        tenant,
        seq,
        *box,
    )


async def fact(conn, doc, as_of, value, **over):
    row = {
        "isin": ISIN,
        "metric": "net_interest_income",
        "fiscal_period": "FY2025-Q3",
        "basis": "standalone",
        "as_of_date": as_of,
        "original_value": Decimal(value),
        "original_unit": "INR_CRORE",
        "value_crores": Decimal(value),
        "fx_rate_inr": None,
        "source_document_id": doc,
        "page": 3,
        "x0": Decimal(1),
        "y0": Decimal(1),
        "x1": Decimal(9),
        "y1": Decimal(9),
    } | over
    cols = ", ".join(row)
    marks = ", ".join(f"${i}" for i in range(1, len(row) + 1))
    await conn.execute(f"INSERT INTO financial_facts ({cols}) VALUES ({marks})", *row.values())


async def seed(db):
    async with db.owner() as o:
        await company(o)
        return await document(o)


async def audit(conn, tenant=None, text="q"):
    await conn.execute(
        """INSERT INTO audit_ledger (tenant_id, request_id, actor, event_type, payload)
           VALUES ($1, $2, 'user-1', 'query', jsonb_build_object('text', $3::text))""",
        tenant,
        uuid.uuid4(),
        text,
    )


async def verify(db):
    async with db.owner() as o:
        return await o.fetchval("SELECT audit_verify()")


# ---------- entity master ----------


@pytest.mark.parametrize("isin", ["HDFCBANK", "US0378331005", "INE040A0103", "ine040a01034"])
async def test_rejects_malformed_isin(db, isin):
    async with db.owner() as o:
        with pytest.raises(CHECK):
            await company(o, isin)


async def test_ticker_periods_cannot_overlap(db):
    sql = """INSERT INTO ticker_history (isin, exchange, symbol, valid_from, valid_to)
             VALUES ($1, 'NSE', 'HDFCBANK', $2, $3)"""
    async with db.owner() as o:
        await company(o)
        await o.execute(sql, ISIN, date(2020, 1, 1), date(2022, 1, 1))
        await o.execute(sql, ISIN, date(2022, 1, 1), None)
        with pytest.raises(asyncpg.ExclusionViolationError):
            await o.execute(sql, ISIN, date(2023, 1, 1), None)


# ---------- tenant isolation ----------


async def private_docs(db):
    await seed(db)
    out = {}
    for tenant, sha in ((A, "b" * 64), (B, "c" * 64)):
        async with db.app(tenant) as c:
            out[tenant] = await document(c, tenant, sha)
            await chunk(c, out[tenant], tenant)
    return out


@pytest.mark.parametrize("table", ["documents", "chunks"])
async def test_tenant_sees_only_own_and_public_rows(db, table):
    await private_docs(db)
    async with db.owner() as o:
        await chunk(o, await o.fetchval("SELECT id FROM documents WHERE tenant_id IS NULL"))
    async with db.app(A) as c:
        rows = await c.fetch(f"SELECT tenant_id FROM {table}")
    assert {r[0] for r in rows} == {A, None}


@pytest.mark.parametrize("tenant", [None, ""])
@pytest.mark.parametrize("table", ["documents", "chunks"])
async def test_no_tenant_context_sees_no_private_rows(db, tenant, table):
    await private_docs(db)
    async with db.app(tenant) as c:
        rows = await c.fetch(f"SELECT tenant_id FROM {table}")
    assert all(r[0] is None for r in rows)


async def test_malformed_tenant_context_fails_closed(db):
    await private_docs(db)
    async with db.app("not-a-uuid") as c:
        with pytest.raises(asyncpg.DataError):
            await c.fetch("SELECT * FROM documents")


async def test_transaction_local_tenant_does_not_leak_to_next_transaction(db):
    await private_docs(db)
    async with db.app() as c:
        async with c.transaction():
            await c.execute("SELECT set_config('app.tenant_id', $1, true)", str(A))
            assert await c.fetchval("SELECT count(*) FROM documents WHERE tenant_id = $1", A) == 1
        assert await c.fetchval("SELECT count(*) FROM documents WHERE tenant_id = $1", A) == 0


async def test_cannot_write_into_other_tenant(db):
    await seed(db)
    async with db.app(A) as c:
        with pytest.raises(DENIED):
            await document(c, B, "d" * 64)


async def test_app_cannot_publish_public_document(db):
    await seed(db)
    async with db.app(A) as c:
        with pytest.raises(DENIED):
            await document(c, None, "d" * 64)


async def test_chunk_cannot_attach_to_other_tenants_document(db):
    docs = await private_docs(db)
    async with db.app(A) as c:
        with pytest.raises(asyncpg.ForeignKeyViolationError):
            await chunk(c, docs[B], A, seq=9)


async def test_private_text_cannot_become_public_chunk(db):
    docs = await private_docs(db)
    async with db.owner() as o:
        with pytest.raises(asyncpg.ForeignKeyViolationError):
            await chunk(o, docs[A], None, seq=9)


async def test_owner_cannot_read_private_rows(db):
    await private_docs(db)
    async with db.owner() as o:
        assert await o.fetchval("SELECT count(*) FROM documents WHERE tenant_id IS NOT NULL") == 0


async def test_same_file_uploaded_by_two_tenants_does_not_reveal_existence(db):
    await seed(db)
    for t in (A, B):
        async with db.app(t) as c:
            await document(c, t, "e" * 64)


async def test_duplicate_file_in_same_scope_is_rejected(db):
    await seed(db)
    async with db.owner() as o:
        with pytest.raises(asyncpg.UniqueViolationError):
            await document(o)


@pytest.mark.parametrize("sql", ["UPDATE documents SET tenant_id = NULL", "DELETE FROM documents"])
async def test_app_cannot_change_documents(db, sql):
    await private_docs(db)
    async with db.app(A) as c:
        with pytest.raises(DENIED):
            await c.execute(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SET ROLE retailedge_owner",
        "ALTER TABLE documents DISABLE ROW LEVEL SECURITY",
        "CREATE TABLE x (i int)",
        "ALTER TABLE audit_ledger DISABLE TRIGGER ALL",
    ],
)
async def test_app_role_cannot_escalate(db, sql):
    async with db.app(A) as c:
        with pytest.raises(DENIED):
            await c.execute(sql)


@pytest.mark.parametrize("box", [(9, 1, 1, 9), (1, 9, 9, 1), (-1, 1, 9, 9)])
async def test_rejects_invalid_bounding_box(db, box):
    doc = await seed(db)
    async with db.owner() as o:
        with pytest.raises(CHECK):
            await chunk(o, doc, box=box)


# ---------- point-in-time facts ----------


async def as_of(db, *args):
    marks = ", ".join(f"${i}" for i in range(1, len(args) + 1))
    async with db.app() as c:
        return [
            r["value_crores"] for r in await c.fetch(f"SELECT * FROM facts_as_of({marks})", *args)
        ]


async def test_point_in_time_reads_around_restatement(db):
    doc = await seed(db)
    async with db.owner() as o:
        await fact(o, doc, date(2025, 1, 20), "100.10")
        await fact(o, doc, date(2025, 4, 20), "98.75")
    assert await as_of(db, date(2025, 1, 19)) == []
    assert await as_of(db, date(2025, 1, 20)) == [Decimal("100.10")]
    assert await as_of(db, date(2025, 4, 19)) == [Decimal("100.10")]
    assert await as_of(db, date(2025, 4, 20)) == [Decimal("98.75")]


async def test_late_extraction_fix_does_not_rewrite_what_we_knew(db):
    doc = await seed(db)
    async with db.owner() as o:
        await fact(o, doc, date(2025, 1, 20), "100")
        before = await o.fetchval("SELECT clock_timestamp()")
        await fact(o, doc, date(2025, 1, 20), "101", revision=2)
    assert await as_of(db, date(2025, 1, 20), before) == [Decimal(100)]
    assert await as_of(db, date(2025, 1, 20)) == [Decimal(101)]


async def test_recorded_at_cannot_be_backdated(db):
    doc = await seed(db)
    old = datetime(2000, 1, 1, tzinfo=UTC)
    async with db.owner() as o:
        await fact(o, doc, date(2025, 1, 20), "100", recorded_at=old)
        assert await o.fetchval("SELECT recorded_at FROM financial_facts") > old


async def test_standalone_and_consolidated_stay_separate(db):
    doc = await seed(db)
    async with db.owner() as o:
        await fact(o, doc, date(2025, 1, 20), "1")
        await fact(o, doc, date(2025, 1, 20), "2", basis="consolidated")
    assert sorted(await as_of(db, date(2025, 2, 1))) == [1, 2]


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE financial_facts SET value_crores = 1",
        "DELETE FROM financial_facts",
        "TRUNCATE financial_facts",
    ],
)
async def test_facts_are_append_only_even_for_owner(db, sql):
    doc = await seed(db)
    async with db.owner() as o:
        await fact(o, doc, date(2025, 1, 20), "100")
        with pytest.raises(BLOCKED):
            await o.execute(sql)


async def test_rerun_cannot_duplicate_fact(db):
    doc = await seed(db)
    async with db.owner() as o:
        await fact(o, doc, date(2025, 1, 20), "100")
        with pytest.raises(asyncpg.UniqueViolationError):
            await fact(o, doc, date(2025, 1, 20), "100")


async def test_app_cannot_write_facts(db):
    doc = await seed(db)
    async with db.app() as c:
        with pytest.raises(DENIED):
            await fact(c, doc, date(2025, 1, 20), "1")


async def test_fact_cannot_cite_private_document(db):
    docs = await private_docs(db)
    async with db.owner() as o:
        with pytest.raises(asyncpg.ForeignKeyViolationError):
            await fact(o, docs[A], date(2025, 1, 20), "1")


@pytest.mark.parametrize(
    ("unit", "original", "fx", "crores"),
    [
        ("INR", "10000000", None, "1"),
        ("INR_LAKH", "12345.67", None, "123.4567"),
        ("INR_CRORE", "-5.25", None, "-5.25"),
        ("INR_MILLION", "15", None, "1.5"),
        ("INR_BILLION", "2", None, "200"),
        ("USD_MILLION", "10", "83.5", "83.5"),
        ("PERCENT", "1.24", None, None),
    ],
)
async def test_accepts_exact_unit_conversion(db, unit, original, fx, crores):
    doc = await seed(db)
    crores = crores and Decimal(crores)
    over = {
        "original_unit": unit,
        "value_crores": crores,
        "fx_rate_inr": fx and Decimal(fx),
    }
    async with db.owner() as o:
        await fact(o, doc, date(2025, 1, 20), original, **over)
    assert await as_of(db, date(2025, 1, 20)) == [crores]


@pytest.mark.parametrize(
    ("unit", "original", "fx", "crores"),
    [
        ("INR_LAKH", "100", None, "100"),
        ("INR_LAKH", "100", None, None),
        ("INR_CRORE", "100", "83.5", "100"),
        ("USD_MILLION", "10", None, "83.5"),
        ("USD_MILLION", "10", None, None),
        ("PERCENT", "1.24", None, "1.24"),
        ("BANANAS", "1", None, "1"),
        ("INR_CRORE", "NaN", None, "NaN"),
        ("INR_CRORE", "Infinity", None, "Infinity"),
    ],
)
async def test_rejects_inconsistent_unit_conversion(db, unit, original, fx, crores):
    doc = await seed(db)
    over = {
        "original_unit": unit,
        "value_crores": crores and Decimal(crores),
        "fx_rate_inr": fx and Decimal(fx),
    }
    async with db.owner() as o:
        with pytest.raises(CHECK):
            await fact(o, doc, date(2025, 1, 20), original, **over)


@pytest.mark.parametrize("period", ["Q3FY25", "FY25", "FY2025-Q5", "FY2025-Q33"])
async def test_rejects_malformed_fiscal_period(db, period):
    doc = await seed(db)
    async with db.owner() as o:
        with pytest.raises(CHECK):
            await fact(o, doc, date(2025, 1, 20), "1", fiscal_period=period)


# ---------- audit ledger ----------


async def test_audit_chain_verifies(db):
    for t in (None, A, B):
        async with db.app(t) as c:
            await audit(c, t)
    async with db.owner() as o:
        assert [r[0] for r in await o.fetch("SELECT seq FROM audit_ledger ORDER BY seq")] == [
            1,
            2,
            3,
        ]
    assert await verify(db) is None


async def test_concurrent_audit_writes_keep_one_gapless_chain(db):
    async def writer(tenant):
        async with db.app(tenant) as c:
            for _ in range(10):
                await audit(c, tenant)

    await asyncio.gather(*(writer(uuid.uuid4()) for _ in range(6)))
    async with db.owner() as o:
        assert await o.fetchval("SELECT count(DISTINCT seq) FROM audit_ledger") == 60
        assert await o.fetchval("SELECT max(seq) FROM audit_ledger") == 60
    assert await verify(db) is None


async def test_chain_verifies_across_session_timezones(db):
    for tz in ("Asia/Kolkata", "America/New_York"):
        async with db.app() as c:
            await c.execute(f"SET timezone = '{tz}'")
            await audit(c)
    async with db.owner() as o:
        await o.execute("SET timezone = 'Asia/Kolkata'")
        assert await o.fetchval("SELECT audit_verify()") is None


async def test_rolled_back_write_leaves_no_gap(db):
    async with db.app() as c:
        tx = c.transaction()
        await tx.start()
        await audit(c)
        await tx.rollback()
        await audit(c)
    assert await verify(db) is None


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM audit_ledger",
        "UPDATE audit_ledger SET actor = 'x'",
        "DELETE FROM audit_ledger",
        "TRUNCATE audit_ledger",
        "SELECT * FROM audit_chain_head",
        "UPDATE audit_chain_head SET seq = 0",
        "SELECT audit_verify()",
        """INSERT INTO audit_ledger (occurred_at, request_id, actor, event_type, payload)
           VALUES ('2020-01-01', gen_random_uuid(), 'x', 'query', '{}')""",
        """INSERT INTO audit_ledger (seq, request_id, actor, event_type, payload)
           VALUES (99, gen_random_uuid(), 'x', 'query', '{}')""",
    ],
)
async def test_app_can_only_append_to_audit(db, sql):
    async with db.app(A) as c:
        with pytest.raises(DENIED):
            await c.execute(sql)


async def test_app_cannot_forge_other_tenants_audit_rows(db):
    async with db.app(A) as c:
        with pytest.raises(DENIED):
            await audit(c, B)


async def test_app_cannot_write_partition_directly(db):
    async with db.owner() as o:
        part = await o.fetchval(
            "SELECT inhrelid::regclass::text FROM pg_inherits "
            "WHERE inhparent = 'audit_ledger'::regclass LIMIT 1"
        )
    async with db.app(A) as c:
        with pytest.raises(DENIED):
            await c.execute(f"INSERT INTO {part} (actor) VALUES ('x')")


async def partition_with_rows(conn):
    return await conn.fetchval("SELECT tableoid::regclass::text FROM audit_ledger LIMIT 1")


@pytest.mark.parametrize("sql", ["UPDATE {t} SET actor = 'x'", "DELETE FROM {t}", "TRUNCATE {t}"])
@pytest.mark.parametrize("direct", [False, True])
async def test_triggers_block_owner_tampering(db, sql, direct):
    async with db.app() as c:
        await audit(c)
    async with db.owner() as o:
        target = await partition_with_rows(o) if direct else "audit_ledger"
        with pytest.raises(BLOCKED):
            await o.execute(sql.format(t=target))


async def test_every_partition_blocks_truncate(db):
    async with db.owner() as o:
        parts = await o.fetch(
            "SELECT inhrelid::regclass::text FROM pg_inherits "
            "WHERE inhparent = 'audit_ledger'::regclass"
        )
        assert len(parts) >= 61
        for (part,) in parts:
            with pytest.raises(BLOCKED):
                await o.execute(f"TRUNCATE {part}")


@pytest.mark.parametrize(
    "tamper",
    [
        'UPDATE audit_ledger SET payload = \'{"text": "forged"}\' WHERE seq = 2',
        "UPDATE audit_ledger SET actor = 'forged' WHERE seq = 2",
        "UPDATE audit_ledger SET occurred_at = occurred_at + interval '1 us' WHERE seq = 2",
        "UPDATE audit_ledger SET tenant_id = gen_random_uuid() WHERE seq = 2",
        "DELETE FROM audit_ledger WHERE seq = 1",
        "DELETE FROM audit_ledger WHERE seq = 2",
        "DELETE FROM audit_ledger WHERE seq = 3",
        "DELETE FROM audit_ledger",
    ],
)
async def test_verify_detects_superuser_tampering(db, tamper):
    async with db.app() as c:
        for i in range(3):
            await audit(c, text=str(i))
    assert await verify(db) is None
    async with db.superuser() as su:
        await su.execute("SET session_replication_role = replica")
        await su.execute(tamper)
    assert await verify(db) is not None


# ---------- migrations ----------

OBJECTS = """SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
             WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'S')
             AND c.relname <> 'alembic_version'"""
FUNCTIONS = """SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
               WHERE n.nspname = 'public' AND NOT EXISTS (SELECT 1 FROM pg_depend d
               WHERE d.objid = p.oid AND d.deptype = 'e')"""


async def test_migration_up_down_up(empty_db):
    cfg = empty_db.alembic()
    await asyncio.to_thread(command.upgrade, cfg, "head")
    async with empty_db.owner() as o:
        assert await o.fetchval(OBJECTS) > 60
    await asyncio.to_thread(command.downgrade, cfg, "base")
    async with empty_db.owner() as o:
        assert await o.fetchval(OBJECTS) == 0
        assert await o.fetchval(FUNCTIONS) == 0
    await asyncio.to_thread(command.upgrade, cfg, "head")


async def test_downgrade_refuses_to_destroy_audit_history(db):
    async with db.app() as c:
        await audit(c)
    with pytest.raises(Exception, match="audit_ledger is not empty"):
        await asyncio.to_thread(command.downgrade, db.alembic(), "base")
    assert await verify(db) is None


async def test_failed_migration_rolls_back_completely(empty_db, monkeypatch):
    from alembic.script import ScriptDirectory

    cfg = empty_db.alembic()
    script = ScriptDirectory.from_config(cfg)
    module = script.get_revision("0001").module
    broken = module.GRANTS + "SELECT no_such_function();"

    def upgrade():
        for sql in (module.ENTITY, module.RLS, module.FACTS, module.AUDIT, broken):
            module.run(sql)

    monkeypatch.setattr(module, "upgrade", upgrade)
    monkeypatch.setattr(ScriptDirectory, "from_config", lambda _cfg: script)
    with pytest.raises(Exception, match="no_such_function"):
        await asyncio.to_thread(command.upgrade, cfg, "head")
    async with empty_db.owner() as o:
        assert await o.fetchval(OBJECTS) == 0

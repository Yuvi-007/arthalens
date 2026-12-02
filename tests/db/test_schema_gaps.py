"""Cases added after mutation testing showed the main suite could not tell them apart."""

import uuid

import pytest
from test_schema import DENIED, A, B, audit, chunk, private_docs, verify


async def test_app_cannot_add_public_chunk(db):
    await private_docs(db)
    async with db.app(A) as c:
        public = await c.fetchval("SELECT id FROM documents WHERE tenant_id IS NULL")
        with pytest.raises(DENIED):
            await chunk(c, public, None)


async def test_app_cannot_add_chunk_for_other_tenant(db):
    docs = await private_docs(db)
    async with db.app(A) as c:
        with pytest.raises(DENIED):
            await chunk(c, docs[B], B, seq=9)


async def test_owner_cannot_read_private_chunks(db):
    await private_docs(db)
    async with db.owner() as o:
        assert await o.fetchval("SELECT count(*) FROM chunks") == 0


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("occurred_at", "'2020-01-01'"),
        ("seq", "99"),
        ("hash", "'x'::bytea"),
        ("prev_hash", "'x'::bytea"),
    ],
)
async def test_app_cannot_set_audit_column(db, column, value):
    # No tenant context, so row-level security is satisfied and only the column grant can refuse.
    async with db.app() as c:
        with pytest.raises(DENIED, match="permission denied"):
            await c.execute(
                f"INSERT INTO audit_ledger ({column}, request_id, actor, event_type, payload) "
                f"VALUES ({value}, gen_random_uuid(), 'x', 'query', '{{}}')"
            )


async def test_app_can_execute_only_the_functions_it_needs(db):
    async with db.app() as c:
        rows = await c.fetch(
            """SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
               WHERE n.nspname = 'public' AND has_function_privilege(p.oid, 'EXECUTE')
               AND NOT EXISTS (SELECT 1 FROM pg_depend d
                               WHERE d.objid = p.oid AND d.deptype = 'e')"""
        )
    assert {r[0] for r in rows} == {"current_tenant", "facts_as_of"}


@pytest.mark.parametrize(
    ("column", "value"),
    [("event_type", "'guardrail'"), ("request_id", f"'{uuid.UUID(int=1)}'")],
)
async def test_verify_detects_tampering_with_column(db, column, value):
    async with db.app() as c:
        await audit(c)
    async with db.superuser() as su:
        await su.execute("SET session_replication_role = replica")
        await su.execute(f"UPDATE audit_ledger SET {column} = {value}")
    assert await verify(db) == "altered row 1"

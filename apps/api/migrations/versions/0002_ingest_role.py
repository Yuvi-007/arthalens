"""retailedge_ingest: least-privilege writer for public filings and facts.

The role itself is cluster-wide and created by infra/postgres/init.sh; this migration only
grants it what ingestion needs. It never sees private tenant rows, never updates or deletes
filings or facts, and has no access to the audit ledger.
"""

from alembic import op

revision = "0002"
down_revision = "0001"

UP = """
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'retailedge_ingest') THEN
        RAISE EXCEPTION 'role retailedge_ingest is missing; run infra/postgres/init.sh first';
    END IF;
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO retailedge_ingest', current_database());
END $$;

GRANT USAGE ON SCHEMA public TO retailedge_ingest;
GRANT EXECUTE ON FUNCTION facts_as_of(date, timestamptz) TO retailedge_ingest;

GRANT SELECT, INSERT ON companies, ticker_history, corporate_actions TO retailedge_ingest;
GRANT UPDATE (name, sector) ON companies TO retailedge_ingest;
GRANT UPDATE (valid_to) ON ticker_history TO retailedge_ingest;
GRANT SELECT, INSERT ON documents, chunks, financial_facts TO retailedge_ingest;

CREATE POLICY ingest_read ON documents FOR SELECT TO retailedge_ingest
    USING (tenant_id IS NULL);
CREATE POLICY ingest_write ON documents FOR INSERT TO retailedge_ingest
    WITH CHECK (tenant_id IS NULL);
CREATE POLICY ingest_read ON chunks FOR SELECT TO retailedge_ingest
    USING (tenant_id IS NULL);
CREATE POLICY ingest_write ON chunks FOR INSERT TO retailedge_ingest
    WITH CHECK (tenant_id IS NULL);
"""

DOWN = """
DROP POLICY ingest_write ON chunks;
DROP POLICY ingest_read ON chunks;
DROP POLICY ingest_write ON documents;
DROP POLICY ingest_read ON documents;
REVOKE ALL ON companies, ticker_history, corporate_actions, documents, chunks,
    financial_facts FROM retailedge_ingest;
REVOKE EXECUTE ON FUNCTION facts_as_of(date, timestamptz) FROM retailedge_ingest;
REVOKE USAGE ON SCHEMA public FROM retailedge_ingest;
DO $$ BEGIN
    EXECUTE format('REVOKE CONNECT ON DATABASE %I FROM retailedge_ingest', current_database());
END $$;
"""


def run(script: str) -> None:
    connection = op.get_bind().connection.dbapi_connection
    assert connection is not None  # noqa: S101  # nosec B101
    connection.run_async(lambda raw: raw.execute(script))


def upgrade() -> None:
    op.execute("SELECT 1")
    run(UP)


def downgrade() -> None:
    op.execute("SELECT 1")
    run(DOWN)

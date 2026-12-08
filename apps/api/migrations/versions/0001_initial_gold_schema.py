"""initial gold schema: entity master, documents, point-in-time facts, audit ledger"""

from alembic import op

revision = "0001"
down_revision = None

ENTITY = """
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE companies (
    isin text PRIMARY KEY CHECK (isin ~ '^IN[A-Z0-9]{9}[0-9]$'),
    name text NOT NULL,
    sector text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ticker_history (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    isin text NOT NULL REFERENCES companies,
    exchange text NOT NULL CHECK (exchange IN ('NSE', 'BSE')),
    symbol text NOT NULL,
    valid_from date NOT NULL,
    valid_to date,
    CHECK (valid_to > valid_from),
    -- One symbol per company per exchange, and one company per symbol, at any date.
    EXCLUDE USING gist (isin WITH =, exchange WITH =, daterange(valid_from, valid_to) WITH &&),
    EXCLUDE USING gist (symbol WITH =, exchange WITH =, daterange(valid_from, valid_to) WITH &&)
);

CREATE TABLE corporate_actions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    isin text NOT NULL REFERENCES companies,
    action_type text NOT NULL CHECK (action_type IN
        ('split', 'bonus', 'dividend', 'rights', 'merger', 'demerger', 'isin_change')),
    ex_date date NOT NULL,
    ratio_numerator numeric CHECK (ratio_numerator > 0),
    ratio_denominator numeric CHECK (ratio_denominator > 0),
    amount_inr numeric CHECK (amount_inr >= 0),
    new_isin text REFERENCES companies,
    CHECK ((action_type = 'isin_change') <= (new_isin IS NOT NULL)),
    UNIQUE NULLS NOT DISTINCT (isin, action_type, ex_date, new_isin)
);
CREATE INDEX ON corporate_actions (new_isin);

-- tenant_key folds NULL (public) to a fixed value so composite foreign keys can enforce that
-- children share their parent's tenant; a NULL in a foreign key would skip the check.
CREATE TABLE documents (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id uuid CHECK (tenant_id <> '00000000-0000-0000-0000-000000000000'),
    tenant_key uuid NOT NULL GENERATED ALWAYS AS
        (coalesce(tenant_id, '00000000-0000-0000-0000-000000000000'::uuid)) STORED,
    isin text NOT NULL REFERENCES companies,
    exchange text NOT NULL CHECK (exchange IN ('NSE', 'BSE')),
    fiscal_year text NOT NULL CHECK (fiscal_year ~ '^FY[0-9]{4}$'),
    doc_type text NOT NULL,
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    s3_key text NOT NULL,
    published_on date NOT NULL,
    ingested_at timestamptz NOT NULL DEFAULT now(),
    -- Per tenant: a global unique hash would tell one tenant what another has uploaded.
    UNIQUE (tenant_key, sha256),
    UNIQUE (id, tenant_key)
);
CREATE INDEX ON documents (isin, published_on);

-- Boxes are PDF points with a top-left origin.
CREATE TABLE chunks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id bigint NOT NULL,
    tenant_id uuid,
    tenant_key uuid NOT NULL GENERATED ALWAYS AS
        (coalesce(tenant_id, '00000000-0000-0000-0000-000000000000'::uuid)) STORED,
    seq integer NOT NULL CHECK (seq >= 0),
    page integer NOT NULL CHECK (page > 0),
    x0 numeric NOT NULL CHECK (x0 >= 0),
    y0 numeric NOT NULL CHECK (y0 >= 0),
    x1 numeric NOT NULL,
    y1 numeric NOT NULL,
    content text NOT NULL,
    CHECK (x1 > x0 AND y1 > y0),
    FOREIGN KEY (document_id, tenant_key) REFERENCES documents (id, tenant_key),
    UNIQUE (document_id, seq)
);
"""

RLS = """
CREATE FUNCTION current_tenant() RETURNS uuid LANGUAGE sql STABLE
    AS $$ SELECT nullif(pg_catalog.current_setting('app.tenant_id', true), '')::uuid $$;

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;
CREATE POLICY app_read ON documents FOR SELECT TO retailedge_app
    USING (tenant_id IS NULL OR tenant_id = (SELECT current_tenant()));
CREATE POLICY app_write ON documents FOR INSERT TO retailedge_app
    WITH CHECK (tenant_id = (SELECT current_tenant()));
CREATE POLICY owner_public ON documents TO retailedge_owner
    USING (tenant_id IS NULL) WITH CHECK (tenant_id IS NULL);

ALTER TABLE chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE chunks FORCE ROW LEVEL SECURITY;
CREATE POLICY app_read ON chunks FOR SELECT TO retailedge_app
    USING (tenant_id IS NULL OR tenant_id = (SELECT current_tenant()));
CREATE POLICY app_write ON chunks FOR INSERT TO retailedge_app
    WITH CHECK (tenant_id = (SELECT current_tenant()));
CREATE POLICY owner_public ON chunks TO retailedge_owner
    USING (tenant_id IS NULL) WITH CHECK (tenant_id IS NULL);

CREATE FUNCTION reject_change() RETURNS trigger LANGUAGE plpgsql
    AS $$ BEGIN RAISE EXCEPTION '% is append-only', TG_TABLE_NAME; END $$;
"""

FACTS = """
CREATE TABLE financial_facts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    isin text NOT NULL REFERENCES companies,
    metric text NOT NULL,
    fiscal_period text NOT NULL CHECK (fiscal_period ~ '^FY[0-9]{4}(-(Q[1-4]|H[12]|9M))?$'),
    basis text NOT NULL CHECK (basis IN ('standalone', 'consolidated')),
    as_of_date date NOT NULL,
    revision smallint NOT NULL DEFAULT 1 CHECK (revision > 0),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    original_value numeric NOT NULL
        CHECK (original_value NOT IN ('NaN', 'Infinity', '-Infinity')),
    original_unit text NOT NULL,
    fx_rate_inr numeric CHECK (fx_rate_inr > 0 AND fx_rate_inr < 'Infinity'),
    value_crores numeric,
    source_document_id bigint NOT NULL,
    -- Facts are visible to every tenant, so they may only cite public documents.
    source_tenant_key uuid NOT NULL GENERATED ALWAYS AS
        ('00000000-0000-0000-0000-000000000000'::uuid) STORED,
    page integer NOT NULL CHECK (page > 0),
    x0 numeric NOT NULL CHECK (x0 >= 0),
    y0 numeric NOT NULL CHECK (y0 >= 0),
    x1 numeric NOT NULL,
    y1 numeric NOT NULL,
    CHECK (x1 > x0 AND y1 > y0),
    -- Exact decimal conversion to crores; IS TRUE stops NULL from passing.
    CONSTRAINT unit_conversion CHECK ((CASE original_unit
        WHEN 'INR' THEN fx_rate_inr IS NULL AND value_crores = original_value * 0.0000001
        WHEN 'INR_LAKH' THEN fx_rate_inr IS NULL AND value_crores = original_value * 0.01
        WHEN 'INR_CRORE' THEN fx_rate_inr IS NULL AND value_crores = original_value
        WHEN 'INR_MILLION' THEN fx_rate_inr IS NULL AND value_crores = original_value * 0.1
        WHEN 'INR_BILLION' THEN fx_rate_inr IS NULL AND value_crores = original_value * 100
        WHEN 'USD_MILLION' THEN value_crores = original_value * fx_rate_inr * 0.1
        WHEN 'PERCENT' THEN fx_rate_inr IS NULL AND value_crores IS NULL
    END) IS TRUE),
    FOREIGN KEY (source_document_id, source_tenant_key) REFERENCES documents (id, tenant_key),
    UNIQUE (isin, metric, fiscal_period, basis, as_of_date, source_document_id, revision)
);
CREATE INDEX ON financial_facts (source_document_id);

CREATE FUNCTION stamp_recorded_at() RETURNS trigger LANGUAGE plpgsql
    AS $$ BEGIN NEW.recorded_at := clock_timestamp(); RETURN NEW; END $$;
CREATE TRIGGER stamp BEFORE INSERT ON financial_facts
    FOR EACH ROW EXECUTE FUNCTION stamp_recorded_at();
CREATE TRIGGER append_only BEFORE UPDATE OR DELETE ON financial_facts
    FOR EACH ROW EXECUTE FUNCTION reject_change();
CREATE TRIGGER no_truncate BEFORE TRUNCATE ON financial_facts
    EXECUTE FUNCTION reject_change();

-- What was public on p_as_of, according to what we had recorded by p_known_at.
CREATE FUNCTION facts_as_of(p_as_of date, p_known_at timestamptz DEFAULT 'infinity')
RETURNS SETOF financial_facts LANGUAGE sql STABLE AS $$
    SELECT DISTINCT ON (isin, metric, fiscal_period, basis) *
    FROM financial_facts
    WHERE as_of_date <= p_as_of AND recorded_at <= p_known_at
    ORDER BY isin, metric, fiscal_period, basis, as_of_date DESC, revision DESC, id DESC
$$;
"""

AUDIT = """
CREATE TABLE audit_chain_head (
    one boolean PRIMARY KEY DEFAULT true CHECK (one),
    seq bigint NOT NULL,
    hash bytea NOT NULL
);
INSERT INTO audit_chain_head (seq, hash) VALUES (0, sha256('retailedge'));

CREATE TABLE audit_ledger (
    seq bigint NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    tenant_id uuid,
    request_id uuid NOT NULL,
    actor text NOT NULL,
    event_type text NOT NULL CHECK (event_type IN
        ('query', 'retrieval', 'sql_execution', 'response', 'guardrail')),
    payload jsonb NOT NULL,
    prev_hash bytea NOT NULL,
    hash bytea NOT NULL,
    PRIMARY KEY (seq, occurred_at)
) PARTITION BY RANGE (occurred_at);
CREATE INDEX ON audit_ledger (request_id);

-- jsonb text form is canonical; epoch avoids any dependence on session time zone.
CREATE FUNCTION audit_hash(prev bytea, r audit_ledger) RETURNS bytea LANGUAGE sql STABLE AS $$
    SELECT sha256(prev || convert_to(jsonb_build_array(
        r.seq, extract(epoch FROM r.occurred_at), r.tenant_id, r.request_id,
        r.actor, r.event_type, r.payload)::text, 'UTF8'))
$$;

-- SECURITY DEFINER: the app role has no access to the chain head. The row lock taken by
-- UPDATE serialises writers, so the sequence is gapless and the chain never forks.
CREATE FUNCTION audit_append() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
    SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE head audit_chain_head;
BEGIN
    UPDATE audit_chain_head SET seq = seq + 1 RETURNING * INTO STRICT head;
    NEW.seq := head.seq;
    NEW.prev_hash := head.hash;
    NEW.hash := audit_hash(head.hash, NEW);
    UPDATE audit_chain_head SET hash = NEW.hash;
    RETURN NEW;
END $$;
CREATE TRIGGER append BEFORE INSERT ON audit_ledger
    FOR EACH ROW EXECUTE FUNCTION audit_append();
CREATE TRIGGER append_only BEFORE UPDATE OR DELETE ON audit_ledger
    FOR EACH ROW EXECUTE FUNCTION reject_change();
CREATE TRIGGER no_truncate BEFORE TRUNCATE ON audit_ledger EXECUTE FUNCTION reject_change();

-- TRUNCATE triggers are not inherited, so each partition needs its own.
DO $$
DECLARE
    start timestamptz := date_trunc('month', now(), 'UTC');
    lo timestamptz;
    hi timestamptz;
    part text;
BEGIN
    PERFORM set_config('timezone', 'UTC', true);
    FOR i IN 0..60 LOOP
        lo := start + make_interval(months => i);
        hi := start + make_interval(months => i + 1);
        part := 'audit_ledger_' || to_char(lo, 'YYYYMM');
        EXECUTE format('CREATE TABLE %I PARTITION OF audit_ledger FOR VALUES FROM (%L) TO (%L)',
                       part, lo, hi);
        EXECUTE format('CREATE TRIGGER no_truncate BEFORE TRUNCATE ON %I '
                       'EXECUTE FUNCTION reject_change()', part);
    END LOOP;
END $$;
CREATE TABLE audit_ledger_default PARTITION OF audit_ledger DEFAULT;
CREATE TRIGGER no_truncate BEFORE TRUNCATE ON audit_ledger_default
    EXECUTE FUNCTION reject_change();

ALTER TABLE audit_ledger ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_ledger FORCE ROW LEVEL SECURITY;
CREATE POLICY app_append ON audit_ledger FOR INSERT TO retailedge_app
    WITH CHECK (tenant_id IS NOT DISTINCT FROM (SELECT current_tenant()));
CREATE POLICY owner_all ON audit_ledger TO retailedge_owner USING (true) WITH CHECK (true);

-- NULL when intact, otherwise a description of the first problem.
CREATE FUNCTION audit_verify() RETURNS text LANGUAGE plpgsql STABLE
    SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE
    r audit_ledger;
    expected bigint := 0;
    prev bytea := sha256('retailedge');
    head audit_chain_head;
BEGIN
    FOR r IN SELECT * FROM audit_ledger ORDER BY seq LOOP
        expected := expected + 1;
        IF r.seq <> expected THEN RETURN 'missing row ' || expected; END IF;
        IF r.prev_hash <> prev OR r.hash <> audit_hash(prev, r) THEN
            RETURN 'altered row ' || r.seq;
        END IF;
        prev := r.hash;
    END LOOP;
    SELECT * INTO STRICT head FROM audit_chain_head;
    IF head.seq <> expected OR head.hash <> prev THEN
        RETURN 'chain head does not match last row ' || expected;
    END IF;
    RETURN NULL;
END $$;
"""

GRANTS = """
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO retailedge_app;
REVOKE EXECUTE ON FUNCTION current_tenant(), reject_change(), stamp_recorded_at(),
    facts_as_of(date, timestamptz), audit_hash(bytea, audit_ledger), audit_append(),
    audit_verify() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION current_tenant(), facts_as_of(date, timestamptz) TO retailedge_app;
GRANT SELECT ON companies, ticker_history, corporate_actions, financial_facts TO retailedge_app;
GRANT SELECT, INSERT ON documents, chunks TO retailedge_app;
-- Column grant: seq, time and hashes are set by the database only.
GRANT INSERT (tenant_id, request_id, actor, event_type, payload)
    ON audit_ledger TO retailedge_app;
"""

DOWN = """
DO $$ BEGIN
    LOCK TABLE audit_ledger IN ACCESS EXCLUSIVE MODE;
    IF EXISTS (SELECT 1 FROM audit_ledger) THEN
        RAISE EXCEPTION 'audit_ledger is not empty; refusing to destroy audit history';
    END IF;
END $$;
DROP FUNCTION audit_verify();
DROP FUNCTION audit_hash(bytea, audit_ledger);
DROP TABLE audit_ledger;
DROP FUNCTION audit_append();
DROP TABLE audit_chain_head;
DROP FUNCTION facts_as_of(date, timestamptz);
DROP TABLE financial_facts;
DROP FUNCTION stamp_recorded_at();
DROP TABLE chunks, documents, corporate_actions, ticker_history, companies;
DROP FUNCTION reject_change();
DROP FUNCTION current_tenant();
DROP EXTENSION btree_gist;
REVOKE ALL ON SCHEMA public FROM retailedge_app;
GRANT USAGE ON SCHEMA public TO PUBLIC;
"""


def run(script: str) -> None:
    # asyncpg's prepared path takes one statement; the raw driver runs a whole script.
    connection = op.get_bind().connection.dbapi_connection
    assert connection is not None  # noqa: S101  # nosec B101
    connection.run_async(lambda raw: raw.execute(script))


def upgrade() -> None:
    op.execute("SELECT 1")  # make sure SQLAlchemy has opened its transaction
    for script in (ENTITY, RLS, FACTS, AUDIT, GRANTS):
        run(script)


def downgrade() -> None:
    op.execute("SELECT 1")
    run(DOWN)

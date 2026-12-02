# PROGRESS

## Milestone 0: Foundation (2026-12-02), awaiting review, nothing committed

### Built
- **Infra** (`infra/`): Postgres 16 (`5434`), Redis, Qdrant and SeaweedFS by default; Kafka and Airflow
  behind profiles. Images pinned by digest, ports bound to localhost, memory limits, SeaweedFS and
  Qdrant telemetry off.
- **Storage:** one `boto3` client for SeaweedFS and AWS S3; `ensure_bucket` applies `infra/s3-cors.json`.
- **Schema** (Alembic `0001`): companies, ticker history, corporate actions, documents, chunks,
  point-in-time `financial_facts`, hash-chained `audit_ledger` (61 monthly partitions plus default).
- **API shell:** settings, Langfuse on/off wiring, `/health` on port `8001`. No business endpoints.

### Verified
- 131 tests pass, including S3 and schema tests against live SeaweedFS and Postgres.
  Coverage 90% of `apps/api/arthalens_api`.
- SeaweedFS: CORS, preflight, range (206/416), presigned GET, expiry, tampering.
- Schema: tenant isolation, audit tampering, point-in-time reads, migration up/down/up, rollback.
- Mutation check: 34 protections broken on purpose. 27 were caught at first; tests were added for 6
  more, and the last is redundant (partition triggers still block truncating the ledger parent).
- Kafka produce/consume and Airflow health checked with profiles on, then stopped.

### Not verified
- Real AWS S3, Langfuse Cloud (no keys yet), and `react-pdf` in a browser.

## Decisions
1. **Langfuse privacy:** mask prompt and filing content; never trace private tenant documents.
   PostgreSQL `audit_ledger` is the 5-year SEBI source of truth. *Policy only so far: nothing is
   traced yet. Masking must be built and tested before the first trace call.*
2. **Reranker isolation:** `/apps/api` has no PyTorch. The BGE reranker becomes a small separate
   inference service, built with the retrieval layer.
3. Langfuse Cloud Hobby; API port `8001`; `bge-small-en-v1.5` (384-d) and `bge-reranker-base`;
   both cap input at 512 tokens. SeaweedFS locally, because MinIO's images are no longer published.

## Known limits
- **Audit:** the app role can only append, and tampering is detected. Someone controlling the owner
  or superuser account could rewrite rows, chain and head together. Real immutability needs the head
  hash exported to external write-once storage.
- **Audit writes** serialise on one chain head, and hold it until commit. Write them in short
  transactions. Nothing in the API writes to the ledger yet.
- **Audit partitions** end 61 months from migration; later rows go to the default partition.
- **Tenant context** is set by the API, so it must come from the verified JWT, never from request input.
- **ISIN changes** (for example, a split) create a new company row linked by `corporate_actions.new_isin`.
- **Secrets:** Postgres passwords apply on first boot only; changing `.env` later does not rotate them.

## Open decisions
1. **Ingestion role:** only `arthalens_owner`, the migration role, can write public documents and
   facts. Recommended: a separate `arthalens_ingest` role. Changes RLS, so it needs approval.
2. **Audit anchor:** where to export the chain head (for example, S3 Object Lock).

## Exact next task
Seed-first ingestion, after review and the ingestion-role decision:
1. User supplies 3-5 real PDFs in `data/seed/` (gitignored).
2. Failing tests first: SHA-256 idempotency, Docling page and box in top-left PDF points, unit
   normalizer.
3. Seed PDF -> SeaweedFS -> Docling -> Postgres and Qdrant, then one citation resolved end to end.

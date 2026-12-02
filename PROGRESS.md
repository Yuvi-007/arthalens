# PROGRESS

## Session 2: Seed-first ingestion (2026-12-02)

### Built (`pipelines/arthalens_pipelines/`)
- **Entity master:** HDFC Bank `INE040A01034` and Bajaj Finserv `INE918I01026`, ISINs and NSE
  listing dates from NSE's `EQUITY_L.csv`, with ISIN check-digit validation. BSE codes are left out
  until verified from an exchange source.
- **Bronze:** SHA-256-keyed upload to `{exchange}/{isin}/{fiscal_year}/{doc_type}/{sha256}.pdf`.
  Refuses a file that doesn't match its hash and never overwrites different content.
- **Silver:** Docling (OCR off, table model on, GPU), cached in `data/silver/` (gitignored) by
  SHA-256. About 11 minutes for the 245 seed pages.
- **Chunking:** one page and one top-left box per chunk; headings kept. Transcripts are split by
  speaker from their two-column layout, with roles moderator, management or analyst.
- **Normalizer:** amounts (Indian and Western grouping, bracketed negatives, rejects `79362,78`),
  units to exact ₹ Crores, standalone versus consolidated, Indian fiscal periods.
- **Gold:** 1,438 chunks in Postgres and Qdrant (`filings_v1`: dense `bge-small-en-v1.5` ONNX via
  fastembed, plus BM25, fused with RRF). Every search is tenant-filtered. 13 hand-checked facts.
- Citation format: `[doc_id:page:x0,y0,x1,y1]`, where `doc_id` is the first 16 hex of the SHA-256.

### Verified
- 136 pipeline tests and 166 API/database tests pass.
- Re-run: 0 uploads, 0 chunks, 0 points, 0 facts in about 30 s; Qdrant point count equals
  Postgres chunk count.
- End to end, three real queries: hit -> citation -> database row -> exact S3 key -> presigned
  range request -> PDF text under the box overlaps the chunk by at least 60%.
- Facts: each value read from the rendered page image and cross-checked with the statement's own
  arithmetic where possible. Each box re-reads its recorded text in a test.
- Quantised ONNX versus full-precision bge-small: document vectors cosine 1.0000. On 5 queries,
  top-1 agrees 4/5 and top-5 overlaps 21/25 (fastembed uses its own query prefix).

### Findings
- **The HDFC results PDF is a scan with an OCR text layer.** The layer has real errors: `79362,78`,
  `19609.96` for 19509.96, letter O for zero. Chunk text inherits them, so facts are never taken
  from text. Citations still point at the right cells.
- **Retrieval ranking is weak without a reranker.** "Gross NPA ratio" ranks a news-release page
  above the NPA table. "GNPA" and "Gross NPA" don't match by keyword, so abbreviation expansion is
  needed.
- The Qdrant API key travels over plain HTTP locally (port bound to 127.0.0.1); production needs TLS.

### Not done
- Automatic fact extraction from tables (only the 13 hand-checked facts so far).
- Re-OCR of scanned pages, the reranker, Airflow DAGs, live scrapers and the UI.

### Exact next task
Session 3 plan approval (AI engine, reranker service, math sandbox, SEBI guardrails).

## Milestone 0.1: Ingestion role (2026-12-02)

- Alembic `0002` grants `arthalens_ingest` select and insert on public documents, chunks and
  facts, plus entity master writes (column-limited updates: company name/sector, ticker `valid_to`).
  It cannot see private tenant rows, update or delete filings and facts, or touch the audit ledger.
- The role is created by `infra/postgres/init.sh`, now idempotent. On an existing volume, run:
  `docker compose -f infra/docker-compose.yml exec postgres bash /docker-entrypoint-initdb.d/init.sh`
  (in Git Bash, prefix with `MSYS_NO_PATHCONV=1`).
- Verified: 166 tests pass. 12 mutations of `0002`: 10 caught (one only after fixing a test that
  passed for the wrong reason); 2 make no behavioural difference.
- Re-ingesting a file uses `ON CONFLICT DO NOTHING`; corrections are new fact revisions, never updates.

## Milestone 0: Foundation (2026-12-02), committed and pushed (`a75b162`)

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
1. **Audit anchor:** where to export the chain head (for example, S3 Object Lock).

## Next task (superseded by Session 2)
Seed-first ingestion on the 6 PDFs in `data/seed/` (gitignored), after plan approval:
1. Pipelines connect as `arthalens_ingest`.
2. Failing tests first: SHA-256 idempotency, Docling page and box in top-left PDF points, unit
   normalizer.
3. Seed PDF -> SeaweedFS -> Docling -> Postgres and Qdrant, then one citation resolved end to end.

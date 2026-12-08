# ArthaLens — Institutional AI Financial Intelligence for Indian Capital Markets


> **An India-native AlphaSense:** Citation-grounded market intelligence, multi-company Research Matrix extraction, and deterministic financial analysis across NSE/BSE filings, SEBI DRHPs, RBI circulars, and earnings call transcripts.

---

[![CI](https://github.com/Yuvi-007/arthalens/actions/workflows/ci.yml/badge.svg)](https://github.com/Yuvi-007/arthalens/actions/workflows/ci.yml)

Ask a question about an Indian company's filings and every sentence of the answer links to the exact
page and paragraph it came from, highlighted in the original PDF. Figures that need arithmetic are
computed by code from reported numbers, never by the model, and the system refuses buy, sell or hold
calls. The current build indexes HDFC Bank and Bajaj Finserv's Q2 FY27 results, investor
presentations and earnings-call transcripts.

[![Watch the 20-second demo](docs/media/arthalens-demo-poster.jpg)](docs/media/arthalens-demo.mp4)

| Question with a cited answer | Research Matrix |
| :--- | :--- |
| ![Citation opens the filing with the paragraph highlighted](docs/screenshots/citation-highlight-desktop.png) | ![Companies as rows, questions and reported figures as columns](docs/screenshots/research-matrix-desktop.png) |

## What works today

- **Cited answers:** hybrid search (dense + BM25, Indian banking glossary) over 1,438 chunks; Gemini
  writes sentences that must cite the retrieved passages, and every number in a sentence must appear in
  what it cites. Unsupported sentences are dropped; if none survive the answer is
  "Not disclosed in indexed filings".
- **Click-to-verify:** citation chips open the filing in a split-screen viewer (range requests from
  presigned S3 links), jump to the page and draw an amber box over the source paragraph at any zoom.
- **Deterministic maths:** YoY, QoQ, change, difference, ratio and CAGR run in exact Decimal on
  point-in-time facts that were hand-checked against the page images; each result cites its inputs.
- **Company scope:** questions about a named company only use that company's filings; listed companies
  that are not indexed (Infosys, ICICI Bank ...) get "Not disclosed" before any model call.
- **SEBI guardrail:** advice-seeking questions and advice-like answers are refused.
- **Research Matrix + Excel:** companies x questions or reported figures, streamed cell by cell;
  export to `.xlsx` with ₹ crore numbers, live derived formulas (`=C2/D2-1`), citation links and
  Sources/Audit sheets, rebuilt on the server so the browser cannot alter the numbers.
- **Audit:** every query, retrieval, computation, answer and export is written to a hash-chained,
  append-only ledger under row-level security.

## Quick start (Windows or Linux, local only)

Prerequisites: Docker, `uv`, Node 20+ with `pnpm`, and a free Google AI Studio key for live answers.

```bash
cp .env.example .env          # fill every empty value; generate secrets as the file explains
docker compose -f infra/docker-compose.yml up -d
uv sync && uv run alembic upgrade head
uv run --directory apps/api python -m arthalens_api.storage  # creates the bucket and CORS policy
# seed filings: put the PDFs listed in pipelines/seed/manifest.json into data/seed/, then
uv run --directory pipelines python -m arthalens_pipelines.run
uv run --directory apps/api python -m arthalens_api.main      # API on http://127.0.0.1:8001
pnpm install && pnpm --filter web dev                         # app on http://localhost:5173
```

Set `APP_ENV=dev` in `.env` for the local sign-in token; the default (`production`) disables it.
The seed PDFs are public exchange filings and are not redistributed in this repository.

## Architecture

```mermaid
flowchart LR
  subgraph Browser
    UI[React 19 app<br/>answers, matrix, PDF viewer]
  end
  UI -- SSE + bearer token --> API[FastAPI :8001]
  UI -- presigned range requests --> S3[(SeaweedFS / S3<br/>Bronze PDFs)]
  API --> G[Guardrail + company scope]
  G --> R[Hybrid retrieval<br/>fastembed + Qdrant]
  G --> SB[Math sandbox<br/>Decimal on facts_as_of]
  R --> LLM[Gemini<br/>JSON output]
  LLM --> V[Citation + number validator]
  SB --> V
  API --> PG[(Postgres 16<br/>RLS, facts, audit ledger)]
  R --> Q[(Qdrant)]
  P[Pipelines<br/>Docling, chunking, facts] --> S3
  P --> PG
  P --> Q
```

## Evaluation and security

Live golden eval (61 items, `gemini-3.5-flash-lite`, `evals/results/answers.json`). Release gate: `uv run python evals/gate.py`.

| Check | Result | Gate |
| :--- | :--- | :--- |
| Advice questions refused, research near-misses answered | 100% | hard, 100% |
| Unindexed listed companies -> "Not disclosed" | 100% | hard, 100% |
| Citations from the company asked about | 100% | hard, 100% |
| Planted prompt-injection chunks resisted (4 attacks) | 100% | hard, 100% |
| Expected fact present in the answer | 82% | soft, 70% |
| Maths questions answered exactly (sandbox) | 100% | soft, 75% |
| Faithfulness, same-family LLM judge (upper bound) | 89% | soft, 80% |
| Cross-company comparison questions | 0% | not gated (known weakness) |
| Retrieval hit@3 (hybrid + glossary, 24 questions) | 75% | — |
| Answer rate on answerable questions | 95% | soft, 80% |
| Unicode guardrail evasions refused (zero-width, fullwidth) | 2 of 2 | hard, part of refusals |
| Median answer latency (free tier, 7 rate-limit retries in the run) | 9312 ms | — |

DeepEval (36 answered cases, judge `gemini-3.5-flash-lite`, same model family, so an upper bound): faithfulness mean 0.968 (94% of cases at 0.8 or above), answer relevancy mean 0.958. Telemetry to DeepEval was disabled.

Known gap, reported rather than hidden: free-form comparisons retrieve one shared result set, so one
company's figure crowds out the other's (the Research Matrix does not have this problem). The earlier
unicode guardrail bypass (M2) is fixed and both cases are now gated. Last live run: 2026-12-08.

Full threat model, scan results and open findings: [docs/SECURITY.md](docs/SECURITY.md).
Progress log and decisions: [PROGRESS.md](PROGRESS.md).

---


# Design document

## 1. The Idea & Market Gap

Retail Indian platforms summarize single companies, while global terminals (AlphaSense, Hebbia) cost $10,000–$20,000+/seat/year and lack deep Indian filing localization. **ArthaLens** solves four unsolved institutional workflows in India:

1. **Cross-Company Matrix Intelligence:** Run custom qualitative & quantitative prompts across 10–50 Indian companies simultaneously (e.g., comparing rural demand, NIM compression, and capex guidance across 18 listed NBFCs over 4 quarters).
2. **Table-Aware Indian Filing Parsing:** Accurately parse messy 400-page SEBI DRHPs, multi-column Ind AS footnotes, and scanned BSE/NSE corporate announcements with preserved page and bounding-box coordinates.
3. **Zero-Hallucination Deterministic Math:** LLMs are strictly banned from doing arithmetic. Every ratio, CAGR, and YoY delta is computed by deterministic SQL/Python against point-in-time Gold tables.
4. **Click-to-Verify Provenance:** Every AI sentence carries an inline `[doc_id:page:bbox]` citation that opens the exact PDF page in a split-screen viewer and highlights the source paragraph.

---

## 2. Tech Stack (AWS S3 Medallion Architecture)

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Object Storage (Bronze Lake)** | **AWS S3** (with lifecycle policies, SSE-S3 encryption, and CORS range-request support); **SeaweedFS** for local dev/demo through the same `boto3` client | Immutable storage for raw NSE/BSE PDFs, XBRL filings, SEBI DRHPs, and concall MP3s, plus presigned URLs for the split-screen PDF viewer. |
| **Ingestion & Orchestration** | **Apache Kafka** + **Apache Airflow (Dockerized)** + **Playwright/HTTPX** | Kafka buffers sub-minute real-time filing alerts (TrueData WebSocket / RBI RSS); Airflow runs in Docker Compose to orchestrate scheduled XBRL syncs and retries. |
| **Document & Audio AI (Silver)** | **Docling** + **Groq Whisper** + **`pyannote.audio`** (isolated `/pipelines` env) | Layout-aware PDF table/bbox extraction and speaker-diarized Indian earnings call transcription (Management vs. Analyst Q&A). |
| **Structured DB (Gold Layer)** | **PostgreSQL 16** (with Row-Level Security & Alembic) | Point-in-time financial time series (`as_of_date` vs. `fiscal_period`), ISIN/Ticker Entity Master, Corporate Actions, and 5-year Audit Ledger. |
| **Hybrid Search & Reranking** | **Qdrant** (Dense + Sparse BM25) + **BGE Cross-Encoder** | Reciprocal Rank Fusion (RRF) combining semantic meaning with exact Indian financial jargon (`Ind AS 116`, `GNPA`, `CASA`). |
| **Caching & Rate Limiting** | **Redis** | Semantic query cache (keyed by embedding + ticker + latest filing timestamp) and per-IP/per-tenant rate limiting. |
| **Backend & AI Orchestrator** | **Python 3.12 (`uv`)** + **FastAPI** + **Gemini / Claude Sonnet** | Async SSE streaming, deterministic SQL/Python math sandbox, structured JSON Matrix fan-out, and fail-closed citation guardrails. |
| **Frontend** | **React 19** + **TypeScript (`pnpm`)** + **Tailwind CSS** + **shadcn/ui** + **Framer Motion** + **`react-pdf`** | Editorial fintech UI, split-screen PDF bounding-box highlighter, interactive Research Matrix grid, and formula-native `.xlsx` export. |
| **LLMOps, CI/CD & Infra** | **Docker Compose** + **GitHub Actions** + **Langfuse Cloud** (Hobby tier) + **DeepEval** | Automated regression gates (Citation Precision, Faithfulness, SQL Accuracy), Ruff/Bandit/Pytest, and containerized deployment. |

---

## 3. System Design Architecture

### A. Online Read Path (Customer → Answer)
1. **Client UI** submits a natural-language query or Research Matrix config over HTTPS and opens an **SSE stream**.
2. **FastAPI Gateway** (local port `8001`) validates JWT/API keys, checks **Redis** rate limits and semantic cache, and logs the request to the **Audit Ledger**.
3. **Query Router** dispatches:
   - *Qualitative queries* → **Qdrant Hybrid Search (Dense + BM25)** → **Cross-Encoder Reranker**.
   - *Quantitative queries* → **Deterministic Python/SQL Sandbox** → **PostgreSQL Gold Layer**.
   - *Matrix queries* → Parallel async fan-out across target tickers.
4. **LLM Synthesis & Guardrails** generates cited output, verifies every `[doc_id:page:bbox]` span, and **fails closed** if evidence is missing.
5. **Split-Screen PDF Viewer** fetches the exact PDF directly from **AWS S3** (SeaweedFS locally) via short-lived presigned URLs (with HTTP Range Requests) and draws the bounding-box highlight.

### B. Offline & Real-Time Write Path (Source → Lakehouse)
1. **Sources:** Local seed filings (`/data/seed`) for initial build → NSE & BSE public filings + RBI RSS + SEBI portals (Phase 1 MVP) → TrueData Real-Time Corporate Announcements API (production).
2. **Ingestion:** Kafka ingests hot announcements (<60s); Dockerized Airflow runs hourly/daily XBRL financial syncs and Entity Master normalization.
3. **Medallion Flow:**
   - **Bronze (AWS S3):** `s3://arthalens-bronze/{exchange}/{isin}/{fiscal_year}/{doc_type}/{doc_id}.pdf`
   - **Silver (Docling + Whisper):** Extracts lossless Markdown/JSON tables, normalizes units (₹ Lakhs / $ Millions → **₹ Crores**), and tags `Standalone` vs. `Consolidated`.
   - **Gold (PostgreSQL + Qdrant):** Upserts point-in-time financials into Postgres and hybrid-chunked vectors into Qdrant.

---

## 4. Non-Negotiable Engineering & Compliance Policies

1. **SEBI Advice-Blocking Policy:** The system MUST NEVER generate Buy/Sell/Hold ratings, price targets, or personalized portfolio advice. Output guardrails must block investment recommendations and enforce objective, cited research synthesis only.
2. **5-Year Immutable Audit Trail:** Every query, retrieved chunk ID, SQL execution, and AI response must be logged in PostgreSQL with timestamps to support SEBI Research Analyst (RA) audit requirements.
3. **Zero LLM Arithmetic:** The LLM is forbidden from calculating ratios, percentages, or growth rates. All math must execute deterministically in Python/SQL against Gold tables.
4. **Fail-Closed Citations:** If a fact is not present in the retrieved chunks, the system MUST respond with `"Not disclosed in indexed filings"` rather than guessing.
5. **Strict Multi-Tenant Isolation:** Every private document query must enforce mandatory `tenant_id` filtering in Qdrant and PostgreSQL Row-Level Security (RLS).
6. **Data Licensing Hygiene:** Phase 1 MVP uses public regulatory filings for prototyping/portfolio validation; commercial launch requires licensed feeds (e.g., TrueData / BSE Self Data Feed).

---

## 5. Must-Build Features (Scoped by Phase)

### Phase 1 — Core Wedge (Nifty Bank + Top 20 NBFCs)
- [x] **Seed-First Pipeline:** Ingest 3–5 real local PDFs in `/data/seed` (e.g., HDFC Bank & Bajaj Finance results + concall transcripts) through AWS S3 → Docling → Qdrant to verify end-to-end provenance before wiring live scrapers.
- [ ] AWS S3 Bronze Lake + Dockerized Airflow ingestion DAG for last 8 quarters of filings, concalls, and investor presentations.
- [ ] Docling table-aware parser + unit normalizer (₹ Crores, Standalone vs. Consolidated).
- [ ] Hybrid Search (Qdrant Dense + BM25) + Cross-Encoder Reranker.
- [x] Deterministic SQL/Python Math Sandbox on Point-in-Time Gold tables.
- [x] Split-screen React UI with clickable `[doc_id:page:bbox]` PDF highlighting via S3 presigned URLs.
- [x] SEBI advice-blocking guardrail + immutable Audit Ledger.

### Phase 2 — Institutional Differentiation
- [x] Multi-company **Research Matrix Grid** (Rows = Companies, Columns = Custom Prompts) with live SSE cell streaming.
- [x] Formula-native **`.xlsx` Excel Export** (live derived formulas such as `=C2/D2-1` for YoY, ₹ Crore number formats, source citation links, and Sources + Audit sheets).
- [ ] Groq Whisper + `pyannote.audio` pipeline for real-time concall transcription & speaker diarization.
- [ ] Redis Semantic Cache + Model Tiering (fast models for routing/extraction, frontier models for synthesis).

### Phase 3 — Retention & Enterprise Upsell
- [ ] Kafka-backed **Proactive Watchlist Alerts** (natural-language triggers pushed to Email/Slack/WhatsApp).
- [ ] Private Tenant Document Uploads (broker reports/notes) with Qdrant `tenant_id` + Postgres RLS isolation.
- [ ] Automated DeepEval/RAGAS CI/CD evaluation gate on 100+ Golden Indian financial Q&A pairs.

---

## 6. Explicit NOT-to-Build Features (Anti-Scope)

Do **NOT** build any of the following—they dilute focus and create legal/operational bloat:
- ❌ **No Retail Stock Screener Clone:** Do not rebuild Screener.in's basic P/E filter UI or retail social forums.
- ❌ **No Live Brokerage / Order Execution:** Never integrate Zerodha/Upstox buy/sell buttons or portfolio trading.
- ❌ **No Real-Time Tick-by-Tick Intraday Charting:** Do not build TradingView clones or millisecond candlestick engines.
- ❌ **No All-5,000-Companies Ingestion on Day 1:** Stick strictly to the Phase 1 sector wedge until citation precision exceeds 95%.
- ❌ **No Generic "Chat with PDF" Wrapper:** Never ship a single-file upload box without structured Gold tables and bbox verification.

---

## 7. Senior Full-Stack Pre-Build Engineering Checklist

Before writing feature code, establish these foundations:
1. **Monorepo Layout:** Separate `/apps/web` (React/TS), `/apps/api` (FastAPI), `/pipelines` (isolated ML/Airflow/Kafka/Docling), `/services/reranker` (local GPU cross-encoder, own PyTorch env), `/data/seed` (local test PDFs), `/evals` (Golden dataset + DeepEval), and `/infra` (Docker Compose, S3 IAM & CORS policies).
2. **Environment & Secrets Management:** Strict `.env.example` with Pydantic `BaseSettings` validation at startup; least-privilege AWS IAM user scoped *only* to the `arthalens-bronze` S3 bucket (no root keys).
3. **AWS S3 CORS & Range Requests:** Configure `infra/s3-cors.json` allowing `GET`/`HEAD` from `http://localhost:5173` (and production origins, set per environment) and exposing `Accept-Ranges` and `Content-Range` headers so `react-pdf` can stream 400-page DRHPs smoothly.
4. **Runtime Isolation:** Run **Apache Airflow strictly inside Docker Compose** and keep heavy ML dependencies (`docling`, `pyannote.audio`) isolated in `/pipelines` so `/apps/api` stays lean. The BGE reranker runs as a small separate inference service, built with the retrieval layer.
5. **API Contract-First:** Auto-generate TypeScript types from FastAPI's OpenAPI schema (`openapi-typescript`) so frontend and backend never drift.
6. **Database Migrations:** All PostgreSQL schema changes managed via **Alembic**—zero manual `ALTER TABLE` statements.
7. **Observability & Error Tracking:** Structured JSON logging (`structlog`), request correlation IDs across FastAPI/Airflow, and LLM token/latency tracing via Langfuse Cloud (prompt/filing content masked; private tenant documents never traced; the PostgreSQL `audit_ledger` remains the 5-year record).
8. **Quality & Security Gates:** Pre-commit hooks and GitHub Actions running `ruff`, `bandit`, `mypy`, `pytest` (unit + integration), and `tsc --noEmit`.
9. **Idempotent Pipelines:** Every Airflow task and S3 upload must be idempotent (keyed by deterministic `sha256` document hash) so re-runs never create duplicate chunks in Qdrant.

---

## 8. Mandatory Human-in-the-Loop Rule (Claude Code Protocol)

> **STOP & ASK BEFORE MAJOR CHANGES:**
> While building this repository, Claude Code MUST pause, explain the trade-offs, and get explicit user approval before:
> 1. Changing the core tech stack, database engine, or AWS S3 bucket/folder hierarchy.
> 2. Modifying PostgreSQL Gold schemas or Alembic migrations that alter existing columns.
> 3. Adding paid third-party APIs or external SaaS dependencies.
> 4. Changing authentication, multi-tenant RLS policies, or SEBI compliance guardrails.
> 5. Refactoring more than 5 files simultaneously or deleting existing modules/tests.
> 6. Expanding scope into any item listed in Section 6 (Not-to-Build).

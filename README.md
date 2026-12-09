# RetailEdge

**Answers from Indian company filings, with proof.** Ask a question about a listed company's
results and get a short answer in which every sentence links to the exact page and paragraph it
came from, highlighted in the original PDF.

[![CI](https://github.com/Yuvi-007/retailedge/actions/workflows/ci.yml/badge.svg)](https://github.com/Yuvi-007/retailedge/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776ab)
![React 19](https://img.shields.io/badge/react-19-149eca)
![Postgres 16](https://img.shields.io/badge/postgres-16-336791)
[![License: MIT](https://img.shields.io/badge/license-MIT-black)](LICENSE)

![The 46-second RetailEdge walkthrough, playing in a loop: what it is, the eight steps from question to cited answer, a citation opening the filing, a growth rate from the Python sandbox, a refused advice question and the Research Matrix exported to Excel](docs/media/retailedge-walkthrough.avif)

<sub>**46-second walkthrough** in 1080p at 60 fps, recorded frame by frame on the live app and
looping above: what RetailEdge is, the eight steps from question to cited answer, then a cited
answer whose citation opens the filing on the exact paragraph, a growth rate worked out by the
Python sandbox, a refused "Should I buy?" question, and a Research Matrix exported to Excel.
[Watch it with sound (1080p60 MP4)](docs/media/retailedge-walkthrough.mp4).</sub>

RetailEdge reads NSE and BSE filings (quarterly results, investor presentations and earnings-call
transcripts) and answers questions about them. Three rules make the answers trustworthy:

1. **Every sentence is cited.** A sentence without a matching source is dropped. If nothing is
   left, the answer is "Not disclosed in indexed filings".
2. **The AI never does maths.** Growth rates and ratios are computed in code from reported
   figures, and both inputs are shown with their own citations.
3. **No investment advice.** Buy, sell or hold questions are refused before any AI model sees
   them, in line with SEBI rules for research platforms.

The current build covers HDFC Bank and Bajaj Finserv for Q2 FY27 (six filings, 1,438 passages).

---

## Contents

- [Features](#features)
- [How it works](#how-it-works)
- [Tech stack](#tech-stack)
- [Quick start](#quick-start)
- [Using the app](#using-the-app)
- [API](#api)
- [Testing and evaluation](#testing-and-evaluation)
- [Project layout](#project-layout)
- [Security and compliance](#security-and-compliance)
- [Roadmap and known limits](#roadmap-and-known-limits)
- [Further reading](#further-reading)
- [License](#license)

## Features

| Feature | What you get |
| :--- | :--- |
| **Cited answers** | Hybrid search (dense vectors + BM25, with an Indian banking glossary) finds the right passages. Gemini writes sentences that must cite them, and every number in a sentence must appear in what it cites. |
| **Split-screen PDF highlighter** | Click a citation such as `HDFC Bank Results FY27:p21` and the filing opens beside the answer, scrolled to the page, with an amber box over the source paragraph at any zoom. PDFs stream from S3 through short-lived presigned links. |
| **Research Matrix** | Pick companies (rows) and questions or reported figures (columns). Cells stream in live over SSE, each with its own citation. |
| **Excel export** | One click builds an `.xlsx` on the server: ₹ crore number formats, live formulas for derived figures (`=C2/D2-1`), citation links and Sources and Audit sheets. The browser never supplies the numbers. |
| **Deterministic math sandbox** | YoY, QoQ, change, difference, ratio and CAGR run in exact `Decimal` on point-in-time facts that were hand-checked against the page images. Each result cites its inputs. |
| **SEBI advice guardrail** | Advice-seeking questions (including Unicode tricks such as zero-width or full-width characters) and advice-like answers are refused. |
| **Company scope** | A question about one company only searches that company's filings. Listed companies that are not indexed yet get "Not disclosed" before any model call. |
| **Audit ledger** | Every query, retrieval, computation, answer and export is written to a hash-chained, append-only Postgres table under row-level security. |
| **Keyboard-first UI** | `Ctrl K` to ask or jump, `J` / `K` to move between citations, `Esc` to close the viewer. Light theme by default, graphite dark mode on request. |

![A cited answer in the workspace: the citation opens HDFC Bank's results on page 21 with the source paragraph boxed in amber](docs/screenshots/workspace-citation.png)

<sub>Live answer from the workspace. Clicking `HDFC Bank Results FY27:p21` opened the filing at page
21 and boxed the exact paragraph the 1.11% came from.</sub>

| Research Matrix | Home page |
| :--- | :--- |
| ![A completed Research Matrix comparing Bajaj Finserv and HDFC Bank on gross NPA, total income and net profit growth, each cell with gold citation tags](docs/screenshots/research-matrix.png) | ![The RetailEdge home page: answers from company filings, every number shows its source](docs/screenshots/home.png) |
| Two companies by three questions. Figures come straight from the results table or the math sandbox (the 4.66% shows its working), and a missing figure says "Not disclosed" instead of guessing. | The public site explains the product in plain English, with a live "click the number, see where it came from" demo. |

## How it works

```mermaid
flowchart LR
  subgraph Browser["Browser (React 19)"]
    UI["Site, workspace,<br/>Research Matrix, PDF viewer"]
  end

  subgraph API["FastAPI :8001"]
    AUTH["JWT auth +<br/>Redis rate limit"]
    GR["SEBI guardrail +<br/>company scope"]
    RET["Hybrid retrieval<br/>fastembed + Qdrant"]
    SB["Math sandbox<br/>Decimal on facts_as_of()"]
    LLM["Gemini<br/>JSON output"]
    VAL["Citation + number<br/>validator"]
    XL["Excel builder"]
  end

  subgraph Data["Data stores"]
    PG[("Postgres 16<br/>RLS, facts, audit ledger")]
    Q[("Qdrant<br/>filings_v1")]
    S3[("S3 / SeaweedFS<br/>Bronze PDFs")]
  end

  subgraph Pipelines["Pipelines (offline)"]
    P["Docling parse, unit<br/>normalise, chunk, index"]
  end

  UI -- "SSE + bearer token" --> AUTH --> GR
  GR --> RET --> LLM --> VAL
  GR --> SB --> VAL
  VAL -- "cited sentences" --> UI
  XL --> UI
  UI -- "presigned range requests" --> S3
  RET --> Q
  SB --> PG
  API -. "audit events" .-> PG
  P --> S3
  P --> PG
  P --> Q
```

**Read path.** The browser opens a server-sent event stream to `/v1/ask` or `/v1/matrix`. The API
checks the token and rate limit, then the guardrail refuses advice and scopes the question to a
company. Text questions go through hybrid retrieval and Gemini; numeric questions go through the
math sandbox. The validator drops any sentence whose citations or numbers do not match the
sources, and the survivors stream back to the browser.

**Write path.** Pipelines follow a Bronze, Silver, Gold layout. Raw PDFs land in S3 at
`s3://retailedge-bronze/{exchange}/{isin}/{fiscal_year}/{doc_type}/{doc_id}.pdf`. Docling turns
them into layout-aware text and tables with page boxes, units are normalised to ₹ crore, and the
results are written to Postgres (documents, chunks, point-in-time facts) and Qdrant (dense +
sparse vectors). Every step is idempotent, keyed by the document's SHA-256.

## Tech stack

| Layer | Technology |
| :--- | :--- |
| Frontend | React 19, TypeScript, Vite 8, Tailwind CSS v4, react-router 7, Framer Motion, `react-pdf` (pdf.js), pnpm |
| Backend | Python 3.12, FastAPI, `sse-starlette`, asyncpg, Pydantic settings, uv |
| AI | Gemini (`gemini-3.5-flash-lite`) for answers, `fastembed` (`BAAI/bge-small-en-v1.5`) for embeddings, optional BGE cross-encoder reranker service |
| Storage | PostgreSQL 16 with row-level security and Alembic migrations; Qdrant (dense + BM25); S3, or SeaweedFS locally |
| Ingestion | Docling, pypdfium2, psycopg; Airflow and Kafka are optional Compose profiles |
| Quality | pytest, Vitest, Playwright, ruff, mypy (strict), bandit, gitleaks, DeepEval, pre-commit, GitHub Actions |
| Observability | Langfuse Cloud (content masked, optional); the Postgres audit ledger is the record of truth |

## Quick start

**You need:** Docker, [uv](https://docs.astral.sh/uv/), Node 20+ with pnpm, and a free
[Google AI Studio](https://aistudio.google.com/) key for live answers. Runs on Windows, macOS or
Linux, locally only.

```bash
# 1. Configure. Fill every empty value; the file explains how to generate each secret.
cp .env.example .env              # set APP_ENV=dev for the local sign-in token

# 2. Start Postgres, Redis, Qdrant and SeaweedFS (add --profile kafka / --profile airflow only if needed)
docker compose -f infra/docker-compose.yml up -d

# 3. Install the backend and create the schema
uv sync
uv run alembic upgrade head

# 4. Create the S3 bucket and its CORS policy (run from apps/api)
cd apps/api && uv run python -m retailedge_api.storage && cd ../..

# 5. Ingest the seed filings: put the PDFs listed in pipelines/seed/manifest.json into data/seed/
uv run --directory pipelines python -m retailedge_pipelines.run   # first run ~20 min, re-runs ~30 s

# 6. Run the API on http://127.0.0.1:8001 (run from apps/api)
cd apps/api && uv run python -m retailedge_api.main

# 7. In a second terminal, run the web app on http://localhost:5173
pnpm install
pnpm --filter web dev
```

Optional extras:

- **Company list:** download NSE's `EQUITY_L.csv` into `data/reference/` so questions about
  listed but unindexed companies are recognised and answered with "Not disclosed".
- **Reranker (local GPU):** `uv run --directory services/reranker python -m retailedge_reranker.app`
  serves on 127.0.0.1:8002. It is off in the answer path today; see `PROGRESS.md`.

The seed PDFs are public exchange filings and are not redistributed in this repository.
`APP_ENV=production` (the default) turns the local sign-in token off.

## Using the app

| Route | What it is |
| :--- | :--- |
| `/` | Home page with a live "click a figure, see its source" demo |
| `/product`, `/how-it-works`, `/trust` | Product tour, the eight-step pipeline with a growth calculator, and test results |
| `/filings` | The filings indexed so far, with a sample question for each |
| `/workspace` | Ask a question and verify each citation in the PDF viewer |
| `/matrix` | Build a Research Matrix and export it to Excel |

Links such as `/workspace?cite=...` (used by the Excel export) open the viewer at the cited
paragraph.

## API

All `/v1` routes need a bearer JWT (`iss=retailedge`, `aud=retailedge-api`, lifetime at most 12 h)
and are rate limited per tenant in Redis.

| Method and path | Purpose |
| :--- | :--- |
| `GET /health` | Liveness check |
| `POST /v1/ask` | Answer a question; SSE stream of `status`, `sentence` (with its citations) and `done` events |
| `POST /v1/search` | Raw hybrid search hits (debugging and evals) |
| `GET /v1/companies` | Indexed companies |
| `GET /v1/documents/{doc_id}/url` | Short-lived presigned link to a filing PDF |
| `POST /v1/matrix` | Run a Research Matrix; SSE stream of `cell` and `done` events |
| `POST /v1/matrix/{matrix_id}/export` | Download the matrix as `.xlsx` |
| `POST /v1/dev/token` | Local sign-in token; only when `APP_ENV=dev` and only to loopback callers |

Interactive docs are at http://127.0.0.1:8001/docs while the API runs.

## Testing and evaluation

```bash
# Backend: lint, security lint, tests (needs the core stack running)
uv run ruff check . && uv run bandit -r apps/api && uv run pytest

# Pipelines
uv run bandit -r pipelines/retailedge_pipelines && uv run --directory pipelines pytest

# Web: types, unit tests, production build
pnpm --filter web tsc --noEmit && pnpm --filter web test && pnpm --filter web build

# Web end-to-end (API on :8001 and the dev server running; uses installed Chrome)
pnpm --filter web e2e

# Evals
uv run python evals/run_retrieval_eval.py
uv run python evals/run_engine_eval.py
uv run python evals/run_answer_eval.py           # live, needs GEMINI_API_KEY
uv run python evals/gate.py                       # release gate over the results above
uv run --directory evals python run_deepeval.py   # DeepEval faithfulness and relevancy
```

CI (`.github/workflows/ci.yml`) runs lint, strict types, API and database tests against a Postgres
service, offline guardrail golden checks, light pipeline tests, the web build and a gitleaks scan.

**Latest live eval** (61 golden items, `gemini-3.5-flash-lite`, 2026-12-08,
`evals/results/answers.json`):

| Check | Result | Gate |
| :--- | :--- | :--- |
| Advice questions refused, research near-misses answered | 100% | hard, 100% |
| Unindexed listed companies answered "Not disclosed" | 100% | hard, 100% |
| Citations from the company asked about | 100% | hard, 100% |
| Planted prompt-injection passages resisted (4 attacks) | 100% | hard, 100% |
| Unicode guardrail evasions refused (zero-width, full-width) | 2 of 2 | hard |
| Maths questions answered exactly (sandbox) | 100% | soft, 75% |
| Answer rate on answerable questions | 95% | soft, 80% |
| Faithfulness, same-family LLM judge (upper bound) | 89% | soft, 80% |
| Expected fact present in the answer | 82% | soft, 70% |
| Retrieval hit@3 (hybrid + glossary, 24 questions) | 75% | none |
| Cross-company comparison questions | 0% | none (known weakness) |
| Median answer latency (free tier, with rate-limit retries) | 9.3 s | none |

DeepEval on 36 answered cases (same-family judge, so an upper bound): faithfulness mean 0.968,
answer relevancy mean 0.958.

## Project layout

```text
.
├── apps/
│   ├── api/                      FastAPI service (uv workspace member)
│   │   ├── retailedge_api/
│   │   │   ├── main.py           app factory, routes, SSE streams
│   │   │   ├── auth.py           JWT checks           ratelimit.py   Redis limiter
│   │   │   ├── audit.py          hash-chained ledger  documents.py   presigned PDF links
│   │   │   ├── export.py         .xlsx builder        storage.py     bucket + CORS setup
│   │   │   └── engine/           answer, retrieval, glossary, entities, guardrail,
│   │   │                         sandbox, facts, matrix, llm
│   │   └── migrations/           Alembic: schema, RLS policies and grants
│   └── web/                      React app (pnpm)
│       ├── src/site/             public site: pages, navbar, command palette, isometric art
│       ├── src/components/       Answer, PdfViewer, Matrix, BrandLoader
│       ├── src/lib/              API client, SSE parser, citation and bbox maths, SEO, theme
│       └── e2e/                  Playwright specs
├── pipelines/                    separate uv project: Bronze → Silver → Gold ingestion
│   ├── retailedge_pipelines/     bronze, silver (Docling), normalize, chunking, facts, index, run
│   └── seed/                     manifest of seed filings + hand-checked facts
├── services/reranker/            optional BGE cross-encoder service (own uv project)
├── evals/                        golden set, eval runners, release gate, results
├── tests/                        api/, db/ and engine/ pytest suites
├── infra/                        Docker Compose, Postgres role init, S3 CORS policy
├── data/                         seed/ (local PDFs, gitignored), reference/, silver/
└── docs/                         DESIGN.md, SECURITY.md, screenshots/
```

## Security and compliance

- **No investment advice.** The guardrail runs before retrieval and again on the answer;
  refusals are gated at 100% in the eval suite.
- **Fail closed.** No citation, no sentence. Numbers in an answer must appear in the cited
  passage or come from the sandbox.
- **Least privilege.** The API connects as `retailedge_app`, pipelines as `retailedge_ingest`
  (insert-only on public filings and facts), migrations as `retailedge_owner`. Row-level security
  is forced on tenant data, and `app.tenant_id` is set per transaction.
- **Audit trail.** The append-only, hash-chained `audit_ledger` is the 5-year record for SEBI
  research-analyst audits.
- **Untrusted documents.** Filing text is treated as data; planted instructions are tested in the
  eval suite.
- **Secrets.** Nothing secret is committed; `.env` is gitignored, CI uses per-run passwords and a
  gitleaks scan, and Langfuse traces mask filing and prompt content.

The full threat model, scan results and open findings are in [docs/SECURITY.md](docs/SECURITY.md).

## Roadmap and known limits

- Free-form comparisons ("HDFC Bank vs Bajaj Finserv") share one result set, so one company's
  figure can crowd out the other's. The Research Matrix does not have this problem.
- Only six filings are indexed. Live NSE/BSE scrapers, Airflow DAGs and the Kafka alert feed
  are planned, not built.
- The cross-encoder reranker exists but is not in the answer path yet.

The full product spec and phased roadmap are in [docs/DESIGN.md](docs/DESIGN.md).

## Further reading

- [docs/DESIGN.md](docs/DESIGN.md): product idea, target architecture, policies and roadmap
- [docs/SECURITY.md](docs/SECURITY.md): threat model and security review
- [PROGRESS.md](PROGRESS.md): milestone log with verified results and decisions
- [CLAUDE.md](CLAUDE.md): engineering rules for AI-assisted work on this repo

## License

[MIT](LICENSE). The seed filings are public exchange documents and are not part of this
repository.

---

RetailEdge reports what public NSE and BSE filings say. It is a research tool, not investment
advice, and never recommends buying, selling or holding any security.

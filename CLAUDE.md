# CLAUDE.md — RetailEdge Agentic Engineering Playbook

## 1. Prime Directive & Approval Gate
You are acting as a Principal Full-Stack & Data/AI Systems Engineer building **RetailEdge** (see `README.md` and the product spec in `docs/DESIGN.md`).
- **Ask Before Major Changes:** NEVER alter the core tech stack (AWS S3, Postgres, Qdrant, FastAPI, React), modify existing DB schemas, add paid APIs, weaken SEBI/security guardrails, or refactor >5 files without presenting a concise plan and receiving explicit user approval first.
- **Plan Before Coding:** For every new module, output a brief 5-bullet implementation plan and wait for confirmation if it touches architecture or contracts.

---

## 2. Active Plugin, Skill & MCP Orchestration Rules

Use the installed ecosystem deliberately—do not code blindly when a specialized skill or agent exists:

1. **ECC (`affaan-m/ECC` — Everything Claude Code):**
   - Run ECC's project onboarding/rules and **Verification Loop** after every milestone to enforce strict linting, tests, and zero regressions.
   - Use ECC's **`agent-architecture-audit`** skill after building the RAG + Deterministic Math orchestrator to audit tool discipline, memory isolation, and guardrail integrity.
   - Run **AgentShield** (`ecc-agentshield`) to audit hooks, permissions, and MCP security boundaries before deployment.
2. **`find-skill`:**
   - Before writing complex boilerplate (e.g., Apache Airflow DAGs, Qdrant hybrid search, Docling parsing, AWS S3 presigned URLs, or Alembic migrations), invoke `find-skill` to discover and load battle-tested domain skills instead of reinventing patterns.
3. **Frontend Design Stack (Anti-"AI Slop" Suite):**
   - **`frontend-design` (Official Anthropic Plugin):** Mandatory for all UI components and page layouts.
   - **`ui-ux-pro-max` (`nextlevelbuilder/ui-ux-pro-max-skill`):** Use for editorial typography pairings, high-density fintech color systems, and bento/matrix layouts.
   - **`vercel-react-best-practices`:** Enforce React 19 performance, suspense boundaries, and zero unnecessary re-renders.
   - **`playwright` MCP:** Mandatory after every UI milestone—launch the dev server, capture desktop & tablet screenshots, inspect layout alignment, verify PDF bounding-box overlays, and fix any visual defects before reporting completion.
4. **`superpowers` (`obra/superpowers`):**
   - Use its `brainstorming` and Red/Green TDD workflows for critical backend logic (Deterministic Math Sandbox, Unit Normalizer, and SEBI Advice-Blocking Guardrail).
5. **`brag`:**
   - At the end of Phase 1 and Phase 2, use `brag` to automatically generate a polished product launch video and visual demo walkthrough showcasing the Split-Screen PDF Citation Highlighter and live Research Matrix.

---

## 3. Frontend Design Philosophy (Dribbble / Awwwards / Framer Standard)

**STRICT BAN ON BASIC "AI SLOP" UI:**
Do NOT generate generic white/purple Tailwind templates, flat default shadcn cards, or cramped chatboxes.

### Design References & Aesthetic Direction
Channel the craft of top **Dribbble**, **Awwwards**, and **Framer** fintech/SaaS showcases—specifically blending **Linear** (precision dark/light surfaces, keyboard-first UX), **Stripe** (crisp editorial typography & data clarity), **Raycast** (`Cmd+K` command palette), and **Bloomberg Terminal** (high-density institutional information hierarchy).

### Concrete UI Rules
- **Typography:** `Mona Sans Variable` (width axis: wide for display, normal for UI) with `Martian Mono Variable` (`font-variant-numeric: tabular-nums`, the `.num` class) for all ₹ Crores figures, percentages and citation badges. The wordmark is the name plus a small rising-bars mark (the favicon's shape, gold centre bar) in an inverted ink box (`src/site/Wordmark.tsx`); no third typeface.
- **Color & Depth:** Light paper (`#f5f5f4`) with near-black ink by default, plus an optional graphite dark mode; chrome (silver) and gold accents for the isometric 3D art (`src/site/iso.tsx`), gold (`--amber`) for citations, emerald for positive deltas, crimson for risk flags. Black pill buttons, subtle 1px hairline borders, soft shadows and a glassy navbar—never loud gradients.
- **Signature Interactions:**
  - **Split-Screen Citation Sync:** Clicking `[HDFC-Q3:p14]` smoothly scrolls the right-hand S3 PDF viewer to page 14 and animates a translucent amber bounding box over the exact source paragraph.
  - **Research Matrix Grid:** Sticky company columns, live streaming shimmer cells via SSE, inline confidence/citation pills, and one-click `.xlsx` export.
  - **Keyboard-First:** `Cmd+K` global ticker/filing switcher, `J/K` citation navigation, and `Esc` to close drawers.

---

## 4. Toolchain, Commands & Session Hygiene

### Locked Package Managers & Environments
- **Backend (`/apps/api`):** Python 3.12 via **`uv`** (never use raw `pip`).
- **Pipelines (`/pipelines`):** Isolated `uv` environment; **Apache Airflow runs strictly via Docker Compose** (never native host install).
- **Frontend (`/apps/web`):** Node 20+ via **`pnpm`** (never mix `npm`/`yarn`).

### Standard Commands
- **Start Infra:** `docker compose -f infra/docker-compose.yml up -d` (add `--profile kafka` / `--profile airflow` before `up` only when needed)
- **Prepare S3 Bucket + CORS:** `uv run python -m retailedge_api.storage` from `apps/api`
- **Run API:** `uv run python -m retailedge_api.main` from `apps/api` (port **8001**; 8000 belongs to another project)
- **Backend Lint & Test:** `uv run ruff check . && uv run bandit -r apps/api && uv run pytest`
- **DB Migrations:** `uv run alembic upgrade head`
- **Pipelines Lint & Test:** `uv run bandit -r pipelines/retailedge_pipelines && uv run --directory pipelines pytest`
- **Seed Ingestion (idempotent):** `uv run --directory pipelines python -m retailedge_pipelines.run` (core stack up; first run ~20 min, re-runs ~30 s)
- **Reranker (local GPU, optional):** `uv run --directory services/reranker python -m retailedge_reranker.app` (127.0.0.1:8002; off in the answer path, see PROGRESS.md)
- **Company reference list (once):** download NSE's `EQUITY_L.csv` to `data/reference/` (gitignored); without it, unindexed companies are not detected
- **Live answer eval (needs GEMINI_API_KEY):** `uv run python evals/run_answer_eval.py`
- **Release gate:** `uv run python evals/gate.py` (after `evals/run_engine_eval.py` and `evals/run_answer_eval.py`); DeepEval: `uv run --directory evals python run_deepeval.py`
- **CI:** `.github/workflows/ci.yml` (lint, types, API + DB tests on a Postgres service, web, light pipeline tests, gitleaks)
- **Evals:** `uv run python evals/run_retrieval_eval.py` and `uv run python evals/run_engine_eval.py`
- **Web dev server:** `pnpm --filter web dev` (http://localhost:5173; needs the API with `APP_ENV=dev` for the local sign-in token)
- **Web unit + E2E:** `pnpm --filter web test` and `pnpm --filter web e2e` (live stack running; uses installed Chrome)
- **Frontend Check:** `pnpm --filter web tsc --noEmit && pnpm --filter web build`

### Git, Secrets & Progress Rules
- **Secrets:** NEVER hardcode or commit AWS keys, API keys, or `.env` files. Verify `.gitignore` before the first commit.
- **S3 CORS:** Maintain `infra/s3-cors.json` exposing `Accept-Ranges` and `Content-Range` for `react-pdf` streaming.
- **Local S3:** SeaweedFS on `http://127.0.0.1:8333`; AWS S3 is selected by leaving `S3_ENDPOINT_URL` empty.
- **PostgreSQL:** host port `5434`. The API connects as `retailedge_app`, pipelines as `retailedge_ingest` (public filings and facts only, insert-only), migrations as `retailedge_owner`. Roles come from the idempotent `infra/postgres/init.sh` (re-run it after adding a role); set `app.tenant_id` per transaction with `set_config(..., true)`. Tests need the core stack running.
- **Langfuse Cloud:** mask prompt/filing content and never trace private tenant documents. `audit_ledger` is the 5-year SEBI source of truth. Empty keys disable tracing.
- **Seed-First Development:** Build and test Docling, Qdrant, and the PDF Highlighter against local seed PDFs in `/data/seed` before wiring live NSE/BSE scrapers.
- **Session Handoff:** After completing any milestone, update `PROGRESS.md` (and check off completed items in the roadmap, `docs/DESIGN.md` Section 5) with what was built, verified test results, and the exact next task.

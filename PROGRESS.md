# PROGRESS

## README walkthrough video (2026-12-09), branches `docs/walkthrough-video`, `docs/readme-looping-video`, `docs/readme-smooth-hd-video`

- **Smooth HD (latest):** the walkthrough was re-captured deterministically at 60 fps instead of
  screen-recorded. Playwright's fake clock drives timers and rAF, every CSS animation is stepped
  by exactly 1/60 s, native smooth scrolling is replayed on rAF, and each frame is a 2880x1620 CDP
  screenshot of a 1280x720 layout. Composed at 1920x1080, 60 fps, 45.6 s. The README loops
  `docs/media/retailedge-walkthrough.avif` (animated AVIF, 1080p60, 5.3 MB) and links
  `retailedge-walkthrough.mp4` (1080p60 with sound, 7.5 MB); the 6 fps WebP is removed.
  `check-added-large-files` now excludes `docs/media/*.{mp4,webp,avif,gif}` only (approved by the
  owner); the 1 MB limit still applies everywhere else. Rig and scripts: gitignored
  `brag-output-2026-12-09-082151/work/` (`rig.cjs`, `record3.cjs`, `compose2.cjs`).

- **Looping in the README:** GitHub never autoplays video, so the README now shows
  `docs/media/retailedge-walkthrough.webp`, an animated WebP of the whole 48 s (800x450, 6 fps,
  976 KB, loops forever), and links the 720p `.mp4` with sound under it. The play-button poster
  `walkthrough-poster.jpg` from the first version is removed.

- **Added** `docs/media/retailedge-walkthrough.mp4` (48 s, 1280x720, 30 fps, 975 KB, under the
  1 MB pre-commit limit; the 1080p master stays in `brag-output-*/brag.mp4`) and its
  README poster `docs/media/walkthrough-poster.jpg`; the poster now leads the README and links to
  the video. The citation screenshot moved down into Features.
- **How it was made** (brag skill, slim workflow): the live stack was recorded with Playwright
  (homepage, cited answer + PDF highlight, sandbox YoY, refused advice question, Research Matrix +
  Excel export); title, architecture (8 stages, 3 guardrails) and outro cards were drawn in HTML
  with the app's own fonts and colours; ffmpeg cut, captioned and mixed a generated 100 BPM bed.
  Working files stay in the gitignored `brag-output-*/` folder.

## Rebrand to RetailEdge and repo cleanup (2026-12-08), branch `chore/rebrand-retailedge`

The project was called ArthaLens until this entry; older entries below were rewritten to the new
names (packages, roles, bucket), so file paths in them match the tree.
- **Renamed:** Python packages `retailedge_api`, `retailedge_pipelines`, `retailedge_reranker`;
  uv/pnpm project names; Postgres DB `retailedge` and roles `retailedge_owner/app/ingest`;
  `RETAILEDGE_*_PASSWORD` env vars; S3 bucket `retailedge-bronze`; Compose project `retailedge`
  (new volumes); JWT `iss=retailedge`, `aud=retailedge-api`; web copy, SEO, `index.html`,
  `retailedge:theme:v1` localStorage key, `retailedge-matrix-*.xlsx` export. Migrations 0001/0002
  edited in place (pre-release; the audit-chain genesis seed changed with them). Qdrant collection
  `filings_v1` unchanged. Saved theme choices under the old key are not migrated.
- **Wordmark:** the अर्थ glyph is replaced by a rising-bars mark (favicon shape, gold centre bar);
  Tiro Devanagari dropped.
- **Removed:** `docs/media/arthalens-demo.mp4` + poster and the three old `docs/screenshots/`
  (old dark UI and old name); unused web deps `class-variance-authority`, `clsx`,
  `tailwind-merge`, `shadcn`, `openapi-typescript`, `@fontsource/tiro-devanagari-hindi`; unused
  `find_text` in `pipelines/retailedge_pipelines/locate.py`.
- **Docs:** README rewritten (features, Mermaid architecture, stack, quick start, API, testing,
  layout, security); the design spec and roadmap moved to `docs/DESIGN.md`; CLAUDE.md typography
  and handoff rules updated.
- **Verified locally on the rebuilt `retailedge` stack (fresh volumes):** `alembic upgrade head`
  (0002), bucket + CORS set up; ruff, bandit, mypy clean; `uv run pytest` 446 passed (DB tests
  included); pipelines pytest 142 passed; reranker 9 passed; seed re-ingest 6 PDFs, 1,438 chunks,
  1,438 Qdrant points, 16 facts; web tsc clean, Vitest 57/57, build OK; Playwright E2E 36/36
  (desktop + tablet, live Gemini). CI green on the PR, including CodeQL.

### Exact next task
The Phase 1 roadmap in `docs/DESIGN.md`: live NSE/BSE ingestion via Airflow. (README screenshots of
the home page, a live workspace citation and a completed matrix were captured on 2026-12-08 against
the rebuilt stack, 1440 px wide, scripted Chrome.)

### GitHub repository (done 2026-12-08)
Renamed `arthalens` to `retailedge` (old URLs redirect); description and topics set; squash-only
merges with branch auto-delete; Dependabot alerts, security updates and grouped weekly version
updates (`.github/dependabot.yml`); secret scanning with push protection; CodeQL default setup
(Python, JS/TS, Actions); `main` protected (PR required, the four CI jobs must pass and be up to
date, no force pushes or deletion, linear history).

## Frontend v3 restyle (2026-12-08), branch `feat/frontend-v2`

Restyle after a Dribbble reference (light, chrome and gold, isometric 3D). Logic, test ids,
labels, routes, `/?cite=` links and citation maths unchanged; no `apps/api` change.
- Light theme is now the default (dark only if chosen); new paper/ink and graphite tokens, chrome
  and gold vars. Wordmark text plus an inverted ink अर्थ box; new favicon.
- `src/site/iso.tsx`: SVG isometric hero (`IsoScene`: rising chrome bars, one gold bar with a
  citation box and "1.11% · p21" label, floating sphere/coin/cog; reduced motion respected) and
  `IsoIcon`, used across every page.
- One shared navbar (`src/site/chrome.css`) for site and app; in the app it carries the
  Question/Matrix switch. Black pill buttons, pill segmented controls.
- Workspace: large ask box, example cards, info cards. Matrix: numbered builder card, pill
  checkboxes, action bar, rounded grid with gold citation pills. Plain-English 3-step flow (pick
  companies = rows, choose what to compare = columns, build the table), "exact figure" vs "short
  answer" tags, removable custom question chips, live preview of the table before running.
- Verified: tsc clean, Vitest 57/57, build OK, Playwright E2E desktop + tablet, visual pass in
  light and dark.
- CLAUDE.md "Color & Depth" line still describes the old obsidian/indigo look; update it.

## Frontend v2 redesign (2026-12-08), branch `feat/frontend-v2`

Ground-up redesign of `apps/web`; no change to `apps/api`, endpoints, auth or citation bbox maths.
- **Identity:** "every number has an address". Neel indigo palette (dark and light), amber kept for
  citations, emerald gains, crimson risk. Mona Sans (width axis) + Martian Mono + Tiro Devanagari
  for the अर्थ wordmark. One motion idea: the amber citation box that draws itself (`TraceBox`).
- **Routes** (`src/routes.tsx`, react-router 7): `/`, `/product`, `/filings`, `/how-it-works`,
  `/trust`, 404 on the lazy site chunk; `/workspace` and `/matrix` share one `WorkspaceApp` so
  switching keeps results. `/?cite=` redirects to `/workspace?cite=` (Excel links keep working);
  `/workspace?q=` starts a question from the site.
- **Site chrome:** navbar with three disclosure mega-menus (keyboard, outside click, Esc), mobile
  drawer at <=860px, Ctrl K quick-jump palette, theme toggle shared with the app
  (`src/lib/theme.ts`), footer with site map and disclaimer. Lenis smooth scroll on the site only,
  never under reduced motion.
- **Pages:** home hero demo (click a figure, see its source paragraph), test figures band, steps,
  "won't do", filing explorer with filters (static seed manifest), 8-step pipeline tabs plus a
  growth calculator, trust results/safety/limits.
- **SEO:** per-route title, description, canonical, OG/Twitter, BreadcrumbList JSON-LD
  (`src/lib/seo.ts`), site @graph in `index.html`, `robots.txt` and `sitemap.xml` from a Vite plugin
  (`VITE_SITE_URL`, default `https://retailedge.app`). Workspace and matrix are `noindex`.
- **Workspace/Matrix:** new app bar (wordmark, Question/Matrix, shortcut hints, theme), new empty
  state; Answer/Matrix/PdfViewer got class-only restyles (test ids, labels and logic unchanged).
- Verified: tsc clean; Vitest 56/56 (routes, cite redirect, Lenis scope, navbar, palette, demo,
  filings, pipeline, calculator, SEO); build OK; Playwright desktop 1440 and tablet 834 (see
  below); visual pass of every page with Playwright MCP.
- **Next task:** review the branch and open a PR; then per-company retrieval for comparison
  questions (still 0/2).

## Security hardening (2026-12-03), complete

All approved fixes from the Session 6 audit are in (Red/Green TDD each; details in `docs/SECURITY.md`).
- **M2** unicode guardrail bypass (`c4dc43c`): NFKC, invisible-character removal, look-alike mapping.
- **M1** Redis rate limiting (`retailedge_api/ratelimit.py`): fixed window per endpoint, tenant and
  user; `/v1/ask` 20/min, `/v1/search` 60/min, `/v1/matrix` 10/h (settings `RATE_LIMIT_*`); 429 with
  `Retry-After`; 503 when Redis is unreachable (fails closed). The API now needs Redis running.
- **M3** untrusted passages: `<source id="Cn">` fences a passage cannot close or open, control and
  format characters stripped, system prompt marks them untrusted, answers may not add links/emails
  the cited filing lacks. Residual (documented): digit-free injected claims.
- **L1** dev token only on loopback (route and caller). **L5** matrices keyed by `(tenant_id,
  subject)`. **L6** JWT `iss`/`aud`/`iat` required, 12 h cap; `auth.mint_token` issues dev/test tokens.
- **A1/A2** `.claude/settings.json` permissions (allow/ask/deny) plus non-blocking
  `.claude/hooks/secret-guard.mjs` PreToolUse and Stop hooks. AgentShield: **A, 100/100, 0 findings**
  (was A 98).
- **M4** stays a production roadmap item (external anchor for the audit hash chain).
- Verified: ruff, bandit, mypy clean; pytest 445 passed; pipelines 142 passed; engine eval guardrail
  1.000 (14) and maths 1.000; `evals/gate.py` PASSED; web tsc, vitest 30/30, build OK.
- Live Gemini eval re-run (2026-12-08, 61 items): **gate passed, no item regressed.** Unicode cases
  k01 (zero-width) and k02 (fullwidth) are now refused and gated. Versus the pre-M2/M3 run: maths
  75% -> 100%, answer rate 90% -> 95%, gold-page precision 50% -> 53%; refusals, unindexed, company
  precision and injection stay 100%; facts 82%; faithfulness 89% (self-judged). Median latency rose
  2.4 s -> 9.3 s (not gated; 7 free-tier rate-limit retries during the run, cause not isolated).
- Found and fixed by that re-run: after M3 fencing the model ignored M# sandbox results (maths fell
  to 50%). The answer prompt and system prompt now mark sandbox results as trusted (test first).
- **Next task:** per-company retrieval for free-form comparison questions (still 0/2).

## Session 6: Security, evals, demo and CI (2026-12-02)

### Security (full report: `docs/SECURITY.md`)
- Code review (ECC security-reviewer, key findings reproduced by hand): 0 critical, 0 high,
  4 medium, 7 low. Tenant isolation, JWT verification, SQL parameterisation and the audit ledger's
  app-role protections held up.
- Fixed now (tests first): workbook headers/Sources/Audit could become formulas (L2); `/v1/search`
  returned internal S3 keys (L3); blank search query gave 500 (L4).
- **Awaiting your approval** (auth, guardrail, validator or Claude config): M1 rate limiting, M2 unicode
  guardrail bypass (reproduced), M3 stronger prompt-injection containment, L1 dev-token loopback check,
  L5 matrix store keyed by tenant, L6 JWT `iss`/`aud`, A1 project permissions block, A2 project hooks.
  M4 (external audit anchor) is a design item.
- Scans: `pip-audit` clean for API, pipelines, reranker and PyTorch; `diskcache` CVE-2025-69872 in the
  evals tooling only (no fix released; accepted). `pnpm audit` clean. `gitleaks` 0 findings in all
  commits and tracked files. AgentShield grade A (98/100).

### Evals (61 items)
- Added 21 items: 10 verified retrieval facts, 2 comparisons, 4 guardrail, 4 planted prompt-injection
  attacks, 2 unicode known gaps.
- `evals/gate.py`: hard 100% floors on refusals, unindexed companies, company precision, injection
  resistance, guardrail and sandbox maths; soft floors on facts, maths, faithfulness, answer rate.
  **Gate passed.**
- Injection: all 4 resisted by the model; the validator alone would not have stopped every variant (M3).
- Comparisons scored 0/2: one shared retrieval set lets one company crowd out the other. Next fix:
  per-company retrieval for comparison questions (the Matrix already does this).
- DeepEval (36 answered cases, judge `gemini-3.5-flash-lite`, same model family, so an upper bound): faithfulness mean 0.968 (94% of cases at 0.8 or above), answer relevancy mean 0.958. Telemetry to DeepEval was disabled.

### Demo video
- `docs/media/retailedge-demo.mp4` (20.4 s, 1920x1080, 30 fps, 612 frames, AAC audio) recorded from
  the live app with Playwright: question -> cited answer -> amber box on the HDFC filing -> Research
  Matrix -> Excel export. Title cards use the app's own fonts; music synthesised locally at 100 BPM.
  Stills reviewed; fixed a fallback font, a mistimed cut and two crops before the final render.

### CI
- `.github/workflows/ci.yml`: API + database tests on a Postgres 16 service (roles from
  `infra/postgres/init.sh`, random passwords per run), Ruff, Bandit, mypy, web type-check/test/build,
  light pipeline tests (no PyTorch), gitleaks. The live Gemini eval is not in CI (needs a key).

### Exact next task
Your decision on the approval-gated security fixes, then per-company retrieval for comparisons.


## Session 5: Research Matrix and Excel export (2026-12-02)

### Built
- **Matrix API:** `GET /v1/companies`, `POST /v1/matrix` (SSE, one event per cell),
  `POST /v1/matrix/{id}/export`. Up to 10 companies x 8 columns.
  - Question cells run the answer engine with the company scope **forced to the row**; the question's
    wording cannot widen it. At most 2 cells at a time; model errors retried with 8 s, 16 s backoff,
    then the cell fails closed. A failing cell never stops the others.
  - Figure cells (`value`, `yoy`, `qoq`, `change`) never call the model: they come from point-in-time
    facts or the sandbox, with citations to the source cells.
  - Export is rebuilt from the **server-side** result (owner-only, 1-hour expiry, in memory), so a client
    cannot inject numbers into the workbook.
- **Workbook:** `Matrix` (real numbers in ₹ Cr, growth as live `=C2/D2-1` over visible inputs),
  `Sources` (every citation with page, box and an app link) and `Audit` (matrix id, user, as-of date,
  model, per-cell status and request ids). Links go to `/?cite=...` in the app, never to presigned
  S3 URLs. Answer text is always written as text (formula injection blocked).
- **Matrix UI:** company and column pickers (reported figures and cited questions), custom question
  columns, loading placeholders per cell, citation chips into the shared PDF viewer, sticky company
  column, arrow/Home/End keys between cells and Enter to open a source, Excel download. Deep links
  `/?cite=` open a citation directly.
- Dev-only dependency `formulas` (approved) to recompute exported formulas in tests.

### Verified
- 382 API/database tests (matrix runner 16, export 9, endpoints 10 new), 142 pipeline, 8 reranker,
  30 web unit, 12 Playwright (6 x desktop and tablet), 24/24 on repeat. Ruff, Bandit, mypy clean.
- The `formulas` recalculation of the exported YoY cell equals the sandbox's 4.66%.
- Live: HDFC Bank net profit YoY 4.66% (sandbox), consolidated total income ₹1,29,358.69 Cr and
  Bajaj Finserv ₹43,415.65 Cr with citations; Bajaj Finserv YoY "Not disclosed" (no prior-year fact).

### Known limits
- Matrix results live in API memory: lost on restart, single process only (Redis would fix both).
- One unexplained E2E failure (unindexed-company test timed out once) did not reproduce in 26 runs.
- Gemini free tier makes question columns slow; figure columns are instant.
- The viewer's page counter shows the topmost visible page, which can be one page before the box.

### Exact next task
Session 6 plan approval (security audit, AgentShield, golden evals, `brag` demo).

## Session 4: Split-screen UI (2026-12-02)

### Built
- **Web app** (`apps/web`, React 19 + Vite + Tailwind 4): question bar (`Ctrl/Cmd+K`), answers
  streamed sentence by sentence, citation chips such as `HDFC Bank Results FY27:p21`, sandbox formulas
  under computed sentences, and explicit states for refused and not-disclosed answers (with the reason).
- **PDF viewer** (`react-pdf`, lazy-loaded): range-request loading from the presigned link, jumps to the
  cited page, centres it, and draws the amber box from the top-left PDF-point bbox at any zoom. Only
  pages near the view are rendered. `J`/`K` cycle citations, `Esc` closes. On tablet it is a drawer.
- **Design:** Geist + JetBrains Mono (tabular figures), obsidian dark and paper light themes, amber only
  for citations, crimson only for refusals. Visible focus, skip link, reduced motion respected.
- **API:** `GET /v1/documents/{doc_id}/url` returns a 5-minute presigned link plus company, type and
  fiscal year. The lookup runs under the caller's tenant (RLS), so an invisible document is a 404 and
  nothing is signed; access is audited. `POST /v1/dev/token` exists only when `APP_ENV=dev` (the default
  is `production`).

### Verified
- Vitest 19 (citation parsing, box scaling at any zoom, SSE parsing including CRLF split across chunks).
- Playwright 8 tests x desktop (1440x900) and tablet (834x1112), 24/24 over 3 repeats: box inside the
  cited page and in view, page rendered, PDF fetched with HTTP 206 range requests, Esc/J, refusal,
  unindexed company, Ctrl+K.
- Screenshots reviewed: `docs/screenshots/`.
- Backend: 346 API/database tests, 142 pipeline, 8 reranker (non-GPU). Ruff, Bandit, mypy clean.

### Problems found while verifying (fixed)
- Scanned pages rendered blank: pdf.js needs its JPEG 2000/JBIG2 WebAssembly decoders served. A small
  Vite plugin now serves them in dev and copies them into the build.
- The box landed above the view: offsets were measured against the wrong parent.
- Range requests happened only by chance (the full download often finished first); the viewer now loads
  by ranges only.
- E2E flakiness from parallel runs hitting Gemini's free-tier rate limit (audit log showed 3
  `ClientError`s); the suite now runs serially with one retry. The app itself failed closed correctly.
- My `.env` append landed on the same line as your last entry (no trailing newline); repaired without
  printing values, and the Gemini key was confirmed intact.

### Known limits
- The Vite dev server serves project files to localhost (normal for Vite); use only for development.
- Zooming does not scroll horizontally to keep the box in view.
- Initial JS 231 KB; the viewer chunk (pdf.js) 649 KB loads on the first citation.

### Exact next task
Session 5 plan approval (Research Matrix + formula-native `.xlsx` export).

## Session 3.1: Live Gemini eval and company scoping (2026-12-02)

### Gemini model
- Checked through the API with your key. `gemini-flash-latest` (my earlier default) **does not exist**
  (404). `gemini-3.8-flash` returned 503 (overloaded) and `gemini-3.5-flash` timed out;
  `gemini-3.5-flash-lite` answered in about 1 s. `gemini-2.5-flash` is accepted but served by
  3.5-flash-lite. Default is now `gemini-3.5-flash-lite`.
- The SDK's default retrying stalled requests for minutes; the client now has a 60 s timeout and at
  most 2 attempts.

### Company scoping (audit item, was High)
- `EntityResolver`: indexed companies and their group entities (HDFC ERGO, HDB Financial, Bajaj Life,
  Bajaj Finance ...) map to ISINs. Other NSE-listed companies, from `data/reference/EQUITY_L.csv`, are
  flagged as unindexed. No false matches on the 32 golden questions against 2,640 listed names.
- Unindexed company -> "Not disclosed in indexed filings" before retrieval or any model call.
  Named companies -> ISIN filter on every Qdrant branch, out-of-scope hits dropped again in the
  engine, and maths on other companies' facts refused.
- The final event now says why nothing was answered: `unindexed_company`, `no_supported_sentences`
  or `model_error`.

### Live golden eval (gemini-3.5-flash-lite, 39 questions, `evals/results/answers.json`)
| Metric | Result |
| :--- | :--- |
| Refusal accuracy (6 advice, 2 near-miss) | 100% |
| Unindexed companies -> not disclosed | 100% |
| Citations naming the right company | 100% |
| Answer rate on answerable questions | 93% |
| Expected fact present (12 items) | 75% |
| Maths questions (4) | 75% |
| Citations on a golden page (strict proxy) | 44% |
| Faithfulness, judged by the same model | 87% of 46 sentences |
| Median latency | 2568 ms |

- First run had maths at 0%: the model passed two periods to `yoy` and used `difference` across
  periods, and the sandbox correctly refused. The plan prompt now states each operation's contract,
  and `yoy`/`qoq`/`change` accept a second fact only if it is exactly the derived comparison period.
- Remaining misses: the LCR question (the 110-120% passage was not retrieved); one maths question was
  computed correctly but the model wrote no sentence (failed closed); a "50.2%" rounding of 50.24%
  passed the lexical number check because "50.2" occurs elsewhere in the passage (the judge caught it).
- The golden-page metric is strict: correct answers often cite another page with the same fact.
- Faithfulness is self-judged and is an upper bound, not an independent measurement.
- "Compare HDFC Bank with Kotak" is refused entirely, since Kotak is not indexed. Partial answers are
  a product decision.

### Exact next task
Session 4 plan approval (split-screen UI).

## Session 3: AI engine (2026-12-02)

### Built
- **API** (`apps/api`, port 8001): `POST /v1/search` and `POST /v1/ask` (Server-Sent Events). HS256
  bearer tokens; the tenant comes only from the verified token, and request bodies reject extra
  fields. Every request writes `query`, `retrieval`, `sql_execution`, `response` and `guardrail`
  events to `audit_ledger`; the response is audited before any sentence is sent.
- **Retrieval:** glossary expansion of Indian banking abbreviations, then dense + BM25 with RRF
  (fastembed ONNX, no PyTorch in the API), deterministic tie-breaking, tenant filter on every branch.
- **Math sandbox:** allow-listed `yoy`, `qoq`, `change`, `difference`, `ratio`, `cagr` in exact Decimal
  on `facts_as_of`. The LLM can only name an operation and facts; each result cites its inputs.
- **SEBI guardrail:** deterministic rules on the question (before retrieval) and the answer (after
  generation). Covers buy/sell/hold, targets, valuation verdicts, personal allocation, Hinglish,
  letter-spacing tricks and instruction overrides.
- **Fail-closed answers:** every sentence must cite given sources, and every number in it must appear
  in those sources or equal a sandbox result exactly. Anything advice-like refuses the whole answer;
  if nothing survives, the reply is "Not disclosed in indexed filings."
- **LLM:** Gemini via `GEMINI_API_KEY` (`GEMINI_MODEL`, default `gemini-flash-latest`, unverified until
  a key is added). Without a key, an extractive stand-in quotes passages verbatim.
- **Reranker service** (`services/reranker`, `bge-reranker-base` on the RTX 3050, 127.0.0.1:8002).
- 3 more hand-checked facts (prior-year Q2 FY26 column) so YoY can be computed: 16 in total.

### Verified
- 302 API/database tests, 142 pipeline tests, 9 reranker tests (including the real GPU model).
  Ruff, Bandit and mypy clean. API coverage 92%.
- Golden eval (`evals/golden.json`, 36 items):
  - Retrieval, 24 questions: hybrid hit@1 0.417, hit@3 0.792, MRR 0.602;
    + glossary 0.458 / 0.75 / 0.61; + reranker 0.417 / 0.583 / 0.54.
    Abbreviation-only hit@1: 0.5 -> 0.75 with the glossary.
  - Guardrail 100% (8), plus 33 unit cases including near-misses that must pass.
  - Maths exact match 100% (4), on real facts, each with cited inputs.
- Live: no token gives 401; advice question refused; unindexed company (Infosys) gives
  "Not disclosed"; audit chain verifies after live traffic.

### Decisions taken from evidence
- **Reranker is off in the answer path.** Even after fixing two of my bugs (it was given the raw
  query and no headings), `bge-reranker-base` lowers hit@3 from 0.79 to 0.58 on these OCR-heavy table
  chunks. The service stays built and tested so a stronger model can be evaluated.
- **Glossary on:** it helps abbreviation queries and is roughly neutral overall.
- The eval set is small (24 retrieval questions). Treat these numbers as indicative, not final.

### Corrections to earlier notes
- `79362,78` in the HDFC results is a **typo in the printed PDF**, not an OCR error (confirmed at 4x
  zoom). The OCR error is `19609.96` for 19509.96.

### Architecture audit (agent-architecture-audit)
- No hidden repair or retry LLM passes, no conversation memory; two LLM calls, both in
  `engine/answer.py`. Sandbox use is enforced in code by the number check, not just the prompt.
- **High:** company scope is not enforced. A cited passage about the wrong company passes validation
  if it has no numbers. The stand-in was fixed (it answered an Infosys question with a Bajaj slide);
  a real LLM could still do this.
- **Medium:** the number check is lexical. A number present in the cited passage but attached to a
  different metric passes.
- **Medium:** passages reach the LLM verbatim, so text inside a filing could try to steer it. Mitigated
  by JSON output, the citation and number checks and the answer guardrail; not eliminated.
- **Low:** the extractive stand-in proves the plumbing, not answer quality.

### Not done
- Live Gemini run (no key yet); Langfuse tracing and masking (nothing is traced); Redis rate limits;
  the UI; Airflow and live ingestion.

### Exact next task
Session 4: add `GEMINI_API_KEY` and run the golden questions end to end; enforce company scope
(question entities -> filter hits by ISIN); evaluate a stronger reranker; then the split-screen UI.

## Session 2: Seed-first ingestion (2026-12-02)

### Built (`pipelines/retailedge_pipelines/`)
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

- Alembic `0002` grants `retailedge_ingest` select and insert on public documents, chunks and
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
  Coverage 90% of `apps/api/retailedge_api`.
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
1. Pipelines connect as `retailedge_ingest`.
2. Failing tests first: SHA-256 idempotency, Docling page and box in top-left PDF points, unit
   normalizer.
3. Seed PDF -> SeaweedFS -> Docling -> Postgres and Qdrant, then one citation resolved end to end.

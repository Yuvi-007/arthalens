# ArthaLens security review and threat model (2026-12-02)

Scope: `apps/api`, `apps/web`, `pipelines`, `services/reranker`, `infra`, migrations and the
project's Claude Code configuration. Local development deployment; nothing is internet-facing.

## How it was checked

| Check | Tool | Result |
| :--- | :--- | :--- |
| Code review | ECC `security-reviewer` agent, findings reproduced by hand | 0 critical, 0 high, 4 medium, 7 low |
| Python dependencies (API, pipelines, reranker) | `pip-audit` 2.x on locked pins | No known vulnerabilities |
| Python dependencies (evals tooling) | `pip-audit` | `diskcache 5.6.3` CVE-2025-69872 (see below) |
| PyTorch CUDA builds | `pip-audit` on the matching PyPI versions | No known vulnerabilities |
| Node dependencies | `pnpm audit` | No known vulnerabilities |
| Secrets in git history (all commits) | `gitleaks` 8.30.1 (checksum verified) | 0 findings |
| Secrets in tracked files | `gitleaks dir`, filtered to `git ls-files` | 0 findings (only the ignored `.env`) |
| Claude Code configuration | `ecc-agentshield` 1.6.0 static + taint | Grade A, 98/100; 2 medium |
| S3 (SeaweedFS) anonymous access | `curl` without signature | 403 (credentials enforced) |

## Assets and trust boundaries

- **Assets:** private tenant documents and chunks; the audit ledger (SEBI evidence); hand-checked
  facts; the Gemini key and database credentials; the integrity of exported workbooks.
- **Boundaries:** browser -> API (HS256 bearer token; tenant only from the token);
  API -> Postgres as `arthalens_app` under forced RLS; pipelines -> Postgres as `arthalens_ingest`
  (public rows only); API -> Qdrant with tenant and ISIN filters on every branch;
  filing text -> LLM (untrusted input); LLM output -> user (validated, fail-closed).

## Threats (STRIDE) and controls

| Threat | Example | Control in place | Gap |
| :--- | :--- | :--- | :--- |
| Spoofing | Forged token, `alg=none` | HS256 pinned, `exp`/`sub` required, 32+ char secret, dev token only with `APP_ENV=dev` | No `iss`/`aud`, no revocation (L6) |
| Tampering | Editing audit rows or exported numbers | Append-only triggers, hash chain, column-level grants; export rebuilt server-side | Owner/superuser can rewrite chain (M4) |
| Repudiation | "I never asked that" | Every query, retrieval, computation, response and export audited before the answer is sent | — |
| Information disclosure | Tenant B reads tenant A's filing | Forced RLS, Qdrant tenant filter, presign lookup under RLS (404 when invisible) | — |
| Denial of service | Many parallel 80-cell matrices | Per-request concurrency 2, request size limits | No per-user rate limit or global cap (M1) |
| Elevation / policy bypass | Getting buy/sell advice, steering the model via filing text | Question and answer guardrails, citation and number validation, scope forcing | Unicode bypass (M2), partial prompt-injection containment (M3) |

## Findings

| ID | Severity | Finding | Status |
| :--- | :--- | :--- | :--- |
| M1 | Medium | No rate limiting or global LLM/embedding concurrency cap | **Open: needs approval** (touches auth/session handling) |
| M2 | Medium | Guardrail bypass with zero-width or fullwidth characters (reproduced) | **Fixed** (NFKC, invisible-character removal, look-alike mapping; 13 new tests) |
| M3 | Medium | Prompt injection only partly contained: digit-free sentences, numbers from another metric, spelled-out numbers, unlisted advice phrasing (reproduced) | **Open: needs approval** (validator/guardrail change) |
| M4 | Medium | Audit hash chain has no external anchor | **Open:** design item (export head hash to write-once storage) |
| L1 | Low | Dev token mints any tenant; only safe while bound to localhost | **Open: needs approval** (auth) |
| L2 | Low | Workbook headers, Sources and Audit rows could become formulas (reproduced) | **Fixed** with test |
| L3 | Low | `/v1/search` returned internal S3 keys | **Fixed** with test |
| L4 | Low | Whitespace-only search query returned 500 | **Fixed** (now 422) with test |
| L5 | Low | Matrix store keyed by subject only, not tenant | **Open: needs approval** (authorization) |
| L6 | Low | JWT lacks `iss`/`aud`/max lifetime | **Open: needs approval** (auth) |
| L7 | Low | 16-hex citation prefix collision (about 2^64 work, own tenant only) | Accepted |
| D1 | Low | `diskcache` pickle deserialization (CVE-2025-69872) via RAGAS, evals tooling only, no fix released | Accepted: not in API or pipelines; cache directory is local |
| A1 | Medium | Project `.claude/settings.json` has no `permissions` block | **Open: needs approval** (Claude permissions) |
| A2 | Medium | No project-level PreToolUse security hooks (user-level ECC hooks do run) | **Open: needs approval** (Claude hooks) |

## Verified sound (selected)
JWT algorithm pinning; tenant-from-token only; RLS with `FORCE` on documents and chunks;
transaction-local tenant context; parameterised SQL everywhere; presign IDs regex-restricted;
SSE payloads JSON-encoded; sandbox allow-list with no `eval`; no `dangerouslySetInnerHTML`;
compose ports bound to 127.0.0.1 with required secrets and digest-pinned images.

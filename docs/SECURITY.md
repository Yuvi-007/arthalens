# RetailEdge security review and threat model (2026-12-02)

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
| Claude Code configuration | `ecc-agentshield` 1.6.0 static + taint | Grade A, 98/100; 2 medium. After A1/A2: **Grade A, 100/100, 0 findings** (2026-12-03) |
| S3 (SeaweedFS) anonymous access | `curl` without signature | 403 (credentials enforced) |

## Assets and trust boundaries

- **Assets:** private tenant documents and chunks; the audit ledger (SEBI evidence); hand-checked
  facts; the Gemini key and database credentials; the integrity of exported workbooks.
- **Boundaries:** browser -> API (HS256 bearer token; tenant only from the token);
  API -> Postgres as `retailedge_app` under forced RLS; pipelines -> Postgres as `retailedge_ingest`
  (public rows only); API -> Qdrant with tenant and ISIN filters on every branch;
  filing text -> LLM (untrusted input); LLM output -> user (validated, fail-closed).

## Threats (STRIDE) and controls

| Threat | Example | Control in place | Gap |
| :--- | :--- | :--- | :--- |
| Spoofing | Forged token, `alg=none` | HS256 pinned; `exp`/`iat`/`sub`/`iss`/`aud` required, 12 h lifetime cap, 32+ char secret; dev token only with `APP_ENV=dev` on loopback | No revocation list |
| Tampering | Editing audit rows or exported numbers | Append-only triggers, hash chain, column-level grants; export rebuilt server-side | Owner/superuser can rewrite chain (M4) |
| Repudiation | "I never asked that" | Every query, retrieval, computation, response and export audited before the answer is sent | — |
| Information disclosure | Tenant B reads tenant A's filing | Forced RLS, Qdrant tenant filter, presign lookup under RLS (404 when invisible) | — |
| Denial of service | Many parallel 80-cell matrices | Per-request concurrency 2, request size limits, Redis rate limits per tenant and user (429) | No global LLM concurrency cap |
| Elevation / policy bypass | Getting buy/sell advice, steering the model via filing text | Question and answer guardrails (unicode-normalised), citation, number and link validation, fenced untrusted passages, scope forcing | Digit-free injected claims rest on the prompt and guardrail (M3 residual) |

## Findings

| ID | Severity | Finding | Status |
| :--- | :--- | :--- | :--- |
| M1 | Medium | No rate limiting or global LLM/embedding concurrency cap | **Fixed** (Redis fixed-window limits per endpoint, tenant and user: ask 20/min, search 60/min, matrix 10/h; 429 with `Retry-After`, 503 if Redis is down (fail closed); 7 tests incl. live Redis). Residual: no global LLM concurrency cap across users |
| M2 | Medium | Guardrail bypass with zero-width or fullwidth characters (reproduced) | **Fixed** (NFKC, invisible-character removal, look-alike mapping; 13 new tests) |
| M3 | Medium | Prompt injection only partly contained: digit-free sentences, numbers from another metric, spelled-out numbers, unlisted advice phrasing (reproduced) | **Mitigated** (each passage fenced in `<source>` tags it cannot close or open, incl. case, spacing, full-width and zero-width variants; control/format characters stripped; system prompt marks fenced text as untrusted; sentences adding a URL or email not in the cited passage are dropped; 19 tests). Residual: digit-free or spelled-out claims still rest on the prompt, citation check and answer guardrail |
| M4 | Medium | Audit hash chain has no external anchor | **Open: production roadmap.** Periodically export the chain head hash to write-once storage (S3 Object Lock in compliance mode) and verify against it, so a database owner cannot silently rewrite history |
| L1 | Low | Dev token mints any tenant; only safe while bound to localhost | **Fixed** (route registered only with `APP_ENV=dev` and a loopback `API_HOST`; non-loopback callers get 403; tests) |
| L2 | Low | Workbook headers, Sources and Audit rows could become formulas (reproduced) | **Fixed** with test |
| L3 | Low | `/v1/search` returned internal S3 keys | **Fixed** with test |
| L4 | Low | Whitespace-only search query returned 500 | **Fixed** (now 422) with test |
| L5 | Low | Matrix store keyed by subject only, not tenant | **Fixed** (keyed by `(tenant_id, subject)`; test) |
| L6 | Low | JWT lacks `iss`/`aud`/max lifetime | **Fixed** (`iss=retailedge`, `aud=retailedge-api`, `iat` required, no future `iat`, lifetime at most 12 h; tests) |
| L7 | Low | 16-hex citation prefix collision (about 2^64 work, own tenant only) | Accepted |
| D1 | Low | `diskcache` pickle deserialization (CVE-2025-69872) via RAGAS, evals tooling only, no fix released | Accepted: not in API or pipelines; cache directory is local |
| A1 | Medium | Project `.claude/settings.json` has no `permissions` block | **Fixed** (allow common `uv`/`pnpm`/read-only git and `gh run`; ask for `git push`; deny reading or editing `.env` and keys, force-push, hard reset, `git clean -fd`, `sudo`, `ssh`/`scp`, `dd`, recursive root deletes) |
| A2 | Medium | No project-level PreToolUse security hooks (user-level ECC hooks do run) | **Fixed** (`.claude/hooks/secret-guard.mjs`: non-blocking PreToolUse warnings for secrets, keys, credential-like strings, history rewrites, pipe-to-shell and env dumps; Stop hook warns on credential-like additions or a staged `.env`) |

## Verified sound (selected)
JWT algorithm pinning; tenant-from-token only; RLS with `FORCE` on documents and chunks;
transaction-local tenant context; parameterised SQL everywhere; presign IDs regex-restricted;
SSE payloads JSON-encoded; sandbox allow-list with no `eval`; no `dangerouslySetInnerHTML`;
compose ports bound to 127.0.0.1 with required secrets and digest-pinned images.

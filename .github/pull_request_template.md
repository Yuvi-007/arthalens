## What and why

<!-- One or two sentences. Link the issue if there is one. -->

## How it was checked

- [ ] `uv run ruff check . && uv run bandit -r apps/api && uv run pytest`
- [ ] `pnpm --filter web tsc --noEmit && pnpm --filter web test && pnpm --filter web build`
- [ ] Playwright E2E (`pnpm --filter web e2e`) for UI changes
- [ ] Evals (`evals/gate.py`) for retrieval, answer or guardrail changes

## Safety

- [ ] No secrets, `.env` files or filing PDFs committed
- [ ] SEBI advice guardrail, RLS policies and audit ledger unchanged, or the change is explained above
- [ ] `PROGRESS.md` updated if this finishes a milestone

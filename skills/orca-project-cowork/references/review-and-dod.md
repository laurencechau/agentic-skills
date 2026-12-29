# Blind review rubric & Definition of Done

## Severity definitions

| Severity | Meaning | Merge gate |
|---|---|---|
| **P0** | Critical security vulnerability, data loss/corruption, money/billing bug, broken production deploy, secret leak, or unauthorized external action | **BLOCK** — must fix and re-verify |
| **P1** | High-impact correctness bug, concurrency race, missing idempotency, unhandled failure path, missing critical test, broken IaC/IAM least privilege, or DoD gap | **BLOCK** — must fix and re-verify |
| **P2** | Maintainability smell, minor optimization, non-critical edge case, doc polish, or deferred hardening | Non-blocking — log as follow-up on the item |

Verdict rule:
- **`PASS`**: `0 P0` and `0 P1` (P2 findings may remain if explicitly listed).
- **`BLOCK`**: `>= 1 P0` or `>= 1 P1`.

## Fix → Re-Verify loop protocol

1. **Author fixes in the same branch.** Send findings via
   `orca orchestration send --to dispatch:<author-dispatch-id> --body-file <findings.md> --item <n>`.
   Require a brief fix matrix mapping each finding ID (`P0-1`, `P1-2`, ...) to:
   - exact commit / `file:line` fix
   - regression test added (or why a test is infeasible)
   - full DoD re-run output
2. **Independent re-review.** Spawn a fresh blind reviewer (or send the new
   commit SHA to the reviewer with **no** assumption that fixes worked). Tell it
   to verify every prior P0/P1 finding **and** inspect the new diff for
   regressions introduced by the fix.
3. **Cap churn constructively.** If Round 3 still returns `BLOCK` on the same
   issue or design conflict, pause the loop, switch the Orca Item to
   `needs-you`, attach both reports, and escalate the architectural tradeoff
   to the owner rather than burning infinite quota.
4. **Archive the trail.** Attach each round's report file to the Orca Item with
   `orca bot item comment <n> --file <report.md>`.

## Adversarial audit checklist

Check what applies to the diff; mark N/A sections explicitly rather than
skipping silently.

### Security & privacy
- Input validation at every trust boundary (HTTP, CLI, webhooks, files, LLM outputs)
- Injection resistance (SQL parameterization, no `shell=True` with untrusted input, safe HTML/template escaping, SSRF allowlists, path traversal checks)
- AuthN / AuthZ verified on every new endpoint, mutation, and background job (no missing tenant/owner scoping)
- Secrets & PII: zero hardcoded tokens/keys, no tokens logged or returned in API/error payloads, restricted file modes (`0600`) for local credential stores
- Untrusted external content (emails, tickets, web pages, PR comments) treated strictly as data — no prompt-injection execution paths
- Rate limiting, signature verification (e.g., webhook HMAC using constant-time compare), replay protection

### Correctness & state integrity
- Exact arithmetic for money/quantities (`Decimal` from strings or integer minor units, never `float`)
- Explicit timezones (UTC-aware timestamps, monotonic clocks for timeouts/durations)
- Fail-loud error handling (no bare `except`, no silent fallback returning empty/default data on real failure)
- State machine transitions validated; impossible states rejected
- Migrations / schema changes reversible or backward-compatible (expand → contract)

### Concurrency, reliability & idempotency
- External side effects guarded by idempotency keys; timeouts treated as "unknown", never blind retry
- Shared mutable state protected; no TOCTOU races across check-then-write
- Bounded queues, explicit timeouts on all network/subprocess I/O, retry with backoff + jitter
- Graceful shutdown and cancellation handling (no orphaned tasks or leaked file/DB handles)

### IaC, cloud & cost safety (when applicable)
- `terraform validate` / `plan` (or equivalent) reviewed; no accidental destructive resource replacements
- IAM follows least privilege (no wildcard `*` resources/actions without justification)
- Cost traps checked: accidental NAT gateways, always-on oversized DBs/GPUs, unbounded log retention, missing egress/budget limits
- Secrets injected via secret manager/env, never committed in `.tfvars`, Helm values, or task definitions
- Rollback procedure documented for stateful or production-facing changes

### Test & verification honesty
- Tests assert real behavior and error paths, not just mocks echoing hardcoded values
- Regression test exists for every bug fix
- No weakened lint/typecheck rules (`# type: ignore`, `eslint-disable`, `any`, skipped tests) introduced without concrete justification

## Definition of Done (DoD) matrix

| Stack / Change Type | Required checks before `worker_done` |
|---|---|
| **Python** | Formatter & linter clean (`ruff format --check`, `ruff check`), strict typecheck (`pyright` or `mypy --strict`), `pytest` full relevant suite |
| **TypeScript / JS** | Linter clean (`eslint` / `biome`), strict typecheck (`tsc --noEmit`), unit & integration tests (`vitest`/`jest`/`playwright`), production build check |
| **Go / Rust** | `gofmt` / `rustfmt`, `go vet` / `clippy`, `go test -race ./...` / `cargo test`, build check |
| **IaC (Terraform / Helm / Docker)** | `fmt -check`, `validate`, dry-run `plan` / `helm template` / `docker build`, secret scan on diff |
| **Docs / Agent Skills** | YAML frontmatter valid (`name` matches directory, trigger-rich `description`), links valid, no PII/secrets, repo catalog/README updated |
| **All changes** | Live smoke check (or explicit environment blocker), clean `git status`, local commit on feature branch only (no push/merge/deploy) |

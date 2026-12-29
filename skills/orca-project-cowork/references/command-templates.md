# Orca command & spec templates

Copy-ready patterns for `orca orchestration` and `orca bot item`. Every flag
below matches Orca's CLI syntax; run `<orca-cli> orchestration worker-start --help`
or `orca bot item <cmd> --help` if your build differs.

> **Shell quoting rule:** Single-quote `--subject`, `--body`, `--question`,
> and `--note` so backticks and `$(...)` stay literal. For multi-line specs,
> diffs, or review findings, always write a file and use `--spec-file`,
> `--body-file`, `--description-file`, or `--text-file` (or `-` for stdin).
> In Bash/zsh/fish, write a literal apostrophe inside single quotes as `'\''`.
> In PowerShell, double apostrophes (`''`).

## 1. Project Lead worker spec (`lead-spec.md`)

Use with `--agent antigravity --model gemini-pro-orchestrator-neon` (or
`--model gemini-4-neon`). Explicitly instruct the Lead to push mechanical work
to `Gemini Helium` (`gemini-helium`) subagents.

```markdown
# Goal
<Clear outcome and acceptance criteria, tied to Orca Item #<n>.>

# Workspace & Git Boundaries
- Work only in this isolated project worktree (`<feature-branch>`). Never touch unrelated workspaces.
- Commit cleanly on this local feature branch when done.
- **DO NOT** push to remote, merge to `main`, open PRs, deploy, spend money, or post externally.

# Quota & Subagent Strategy (Neon Lead -> Helium Subagents)
- You own architecture, task decomposition, integration, conflict resolution, and final verification.
- Delegate modular implementation edits, unit/integration tests, documentation updates, and parallel read-only codebase research to **`Gemini Helium` (`gemini-helium`) subagents** via `invoke_subagent` (set `Model: "flash"` only if Helium is unavailable; prefer `gemini-helium` / explicit Helium selection). Do NOT burn Neon turns on repetitive file scans or boilerplate loops.
- Keep subagent scopes disjoint so edits do not collide.

# Definition of Done (verify before sending `worker_done`)
- Zero lint/formatter errors: `<lint cmd>`
- Strict typecheck passing: `<typecheck cmd>`
- Unit & integration tests passing: `<test cmd>`
- IaC / config validation (if applicable): `<iac cmd>`
- Live smoke check against the real code path (report exact output or exact env blocker)
- Clean `git status` and local commit hash reported

# Report Format
Return:
1. Summary of changes and architectural decisions
2. Exact files created/modified
3. Verification commands run and exact results (pass/fail counts)
4. Local branch name and commit hash
5. Known limitations, deferred P2 items, or owner decisions needed
```

Launch command (default for MVPs, prototypes, and active builds — keeps the
worktree cleanly under its own repo with direct 1-hop coordinator ↔ Lead mail):

```bash
orca orchestration worker-start \
  --spec-file /path/to/lead-spec.md \
  --task-title '<concise task title>' \
  --worktree new-top-level \
  --repo name:<project> \
  --agent antigravity \
  --model gemini-pro-orchestrator-neon \
  --item <n> \
  --json
```

If you need a specific base branch (for example, stacking on an existing
feature branch), add `--base-branch <ref>`. Reserve `--worktree new-child` for
quick, throwaway one-off chores rather than ongoing project worktrees.

## 2. Routine / surgical worker spec (`fix-spec.md`)

Use `--model gemini-helium` directly for targeted bugfixes, small PR cleanups,
documentation updates, config tweaks, and clearly specified changes.

```markdown
# Goal
<Single concrete fix or update for Orca Item #<n>.>

# Scope
- Files expected to change: `<path1>`, `<path2>`
- Out of scope: unrelated refactors, dependency upgrades, formatting untouched files

# Safety
- Commit locally on this isolated worktree branch only.
- Do NOT push, merge to `main`, deploy, or post externally.

# Verification
- Run `<targeted test cmd>`, `<lint cmd>`, `<typecheck cmd>`.
- Confirm `git diff --stat` matches intended scope.
- Report exact command outputs, branch name, and commit hash.
```

Launch command (use `--worktree new-top-level` for active repo work; switch to
`--worktree new-child` only for quick, throwaway one-off chores):

```bash
orca orchestration worker-start \
  --spec-file /path/to/fix-spec.md \
  --task-title '<concise fix title>' \
  --worktree new-top-level \
  --repo name:<project> \
  --agent antigravity \
  --model gemini-helium \
  --item <n> \
  --json
```

## 3. Independent Blind Reviewer spec (`blind-review-spec.md`)

Give the reviewer **zero** authoring chat history, rationalizations, or
"why this is safe" claims. Point it at the commit/diff and let the code speak.

```markdown
# Role: Independent Blind Reviewer (READ-ONLY)
You are auditing `<feature-branch>` at commit `<commit-sha>` (base: `<base-branch>`) in a separate read-only child worktree. You have no prior context from the authoring worker.

# Rules
- **READ-ONLY.** Do NOT edit repository files, commit, push, merge, deploy, or contact external services.
- You may run read-only inspection commands (`git diff <base-branch>...HEAD`, `git log`, search, read files) and non-mutating checks/tests.
- Verify every claim against the actual code. Assume subtle bugs exist until disproven.

# Audit Scope
1. **Security & Privacy:** injection, auth/authz gaps, SSRF/path traversal, hardcoded secrets/PII, unsafe deserialization, prompt injection boundaries, excessive IAM/permissions.
2. **Correctness & Edge Cases:** boundary conditions, error swallowing, partial-failure handling, silent data corruption, type safety.
3. **Concurrency & State:** races, TOCTOU, idempotency on retries/timeouts, unbounded queues/memory, deadlocks, lock ordering, graceful shutdown.
4. **IaC & Cost/Operations:** networking/NAT traps, IAM least privilege, missing timeouts/alerts/rollback, migration safety, drift risks (if applicable).
5. **Test & Verification Integrity:** tests that mock away the real bug, missing negative/edge-case tests, skipped checks.

# Output Format (write full report to `<report-path>` and summarize in `worker_done`)
- **Verdict:** `PASS` (0 P0, 0 P1) or `BLOCK` (any P0 or P1)
- **Summary Counts:** P0: `<n>`, P1: `<n>`, P2: `<n>`
- **Findings** (sorted P0 -> P1 -> P2):
  - `[P0|P1|P2] <file>:<line> — <short title>`
    - **Issue:** concrete failure scenario / exploit / corruption path
    - **Evidence:** relevant code/line behavior
    - **Required fix:** minimal actionable fix (and test to prove it)
- **Verification gaps:** checks you could not run and why
```

Launch command:

```bash
orca orchestration worker-start \
  --spec-file /path/to/blind-review-spec.md \
  --task-title 'Blind review: <feature>' \
  --worktree new-child \
  --repo name:<project> \
  --agent antigravity \
  --model gemini-4-neon \
  --base-branch <feature-branch> \
  --item <n> \
  --json
```

> **Note:** For routine doc-only or tiny isolated fixes, a Helium blind
> reviewer is often sufficient. For auth, billing, concurrency, IaC, or
> production paths, use a frontier tier (`gemini-4-neon` or `gemini-4-carbon`)
> for the blind audit while keeping authoring execution Helium-first.

## 4. Reopening / steering an owned worker

Continue an existing worker on its owned branch instead of spawning a duplicate
worktree:

```bash
# Send blind-review P0/P1 findings back to the authoring worker (even after it settled)
orca orchestration send \
  --to dispatch:<author-dispatch-id> \
  --subject 'Fix P0/P1 blind review findings' \
  --body-file /path/to/findings.md \
  --item <n> \
  --json

# Interrupt a busy worker going down the wrong path
orca orchestration send \
  --to dispatch:<dispatch-id> \
  --subject 'Stop refactor and narrow scope' \
  --body 'Keep changes limited to src/billing/webhook.py and its tests. Do not touch src/auth/.' \
  --interrupt \
  --json

# Fail fast if worker is busy/settled instead of queuing
orca orchestration send \
  --to dispatch:<dispatch-id> \
  --subject 'Status check on DoD' \
  --body 'Confirm whether pytest and pyright have finished.' \
  --delivery immediate \
  --json
```

## 5. Orca Item lifecycle commands

```bash
# Check for an existing item before creating a new one
orca bot item list --link pr:owner/repo#42 --json

# Create an item (planned until a worker actually starts)
orca bot item add \
  --title 'Ship billing webhook handler' \
  --description-file /path/to/item-desc.md \
  --done-means 'Lint, strict typecheck, tests, smoke check pass; blind review PASS (0 P0, 0 P1); owner push decision requested.' \
  --status planned \
  --json

# Attach full review report as a file (never dump huge reports into chat)
orca bot item comment <n> \
  --text 'Blind review round 2 verdict: PASS (0 P0, 0 P1, 2 P2 follow-ups). Full report attached.' \
  --file /path/to/review-round-2.md \
  --json

# Link a PR, URL, or file path
orca bot item link <n> pr:owner/repo#42 --json

# Move to needs-you when an owner decision is required
orca bot item set <n> \
  --status needs-you \
  --ask 'Blind review passed. Approve push and PR?' \
  --option 'Push and open PR | Push feature branch and open PR' \
  --option 'Hold locally | Keep commits local for now' \
  --recommended 1 \
  --json

# Move to waiting when blocked on an external system/person
orca bot item set <n> \
  --status waiting \
  --note 'Waiting on staging API credentials from vendor.' \
  --json

# Close once done-means is verified
orca bot item done <n> --json
```

## 6. Graduating a validated project to a Dedicated Project Bot

Only after a project is validated/live with paying users (or requires ongoing
ops, PR monitoring, or customer workflows), propose a dedicated Tier 2 Project
Bot (`SOUL.md`/`MEMORY.md`, Items, Automations, and cross-bot mail) instead of
paying relay-token overhead during early MVP validation:

```bash
orca bot create \
  --offer \
  --name <project-bot> \
  --purpose 'Own ongoing ops, PR monitoring, and customer workflows for <project>.' \
  --worktree path:/path/to/project-worktree \
  --json
```

`--offer` presents a confirmation card to the owner; the bot is created only
when they accept.

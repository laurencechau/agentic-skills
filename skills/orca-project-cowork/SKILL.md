---
name: orca-project-cowork
description: Coordinate one or more software or product projects in Orca across a Portfolio Coordinator, Project Lead workers, Helium subagents, and independent Blind Reviewers while keeping model quota under control. Use whenever orchestrating multi-project or multi-worktree work in Orca, launching supervised workers (`orca orchestration worker-start`), routing tasks between Neon/frontier orchestrators and Gemini Helium execution workers, running blind security/production-readiness review loops, tracking deliverables via Orca Items (`orca bot item`), or enforcing worktree hygiene and no-push/no-deploy safety guardrails.
---

# Orca project cowork

Multi-project cowork in Orca breaks down in two predictable ways: the
coordinator drowns in raw repo context until it loses track of priorities, or
frontier model quota gets burned on mechanical edits, test boilerplate, and
repetitive searches. This skill defines a repeatable role, model-tiering,
worktree-isolation, and blind-review protocol that keeps the coordinator sharp,
keeps quota spend proportional to task difficulty, and prevents unreviewed or
unapproved changes from escaping a feature branch.

## Principles

1. **Coordinator stays thin.** The Portfolio Coordinator owns priorities,
   cross-project sequencing, Orca Items, and owner communication. It does not
   edit repository code or pull raw file trees into its own context — it
   delegates repo work via `orca orchestration`.
2. **Helium-first quota discipline.** Default to `gemini-helium` for routine
   execution, surgical fixes, docs, tests, and parallel codebase research.
   Reserve frontier/orchestrator tiers (`gemini-pro-orchestrator-neon`,
   `gemini-4-neon`) for Project Lead architecture, decomposition, integration,
   and cross-cutting judgment. **`gemini-4-carbon` is frontier paid tier (like
   Neon) — never treat it as a low-cost replacement for Helium.**
3. **One project, clean top-level worktree by default.** For MVPs, prototypes,
   and active builds (~90% of projects), default to
   `--worktree new-top-level --repo <project>` so each project worktree lives
   cleanly under its own repository in Orca instead of cluttering the
   coordinator bot's sidebar — while keeping direct 1-hop coordinator ↔ Project
   Lead communication (zero extra relay quota). Reserve `--worktree new-child`
   for quick, throwaway one-off chores (and ephemeral read-only blind reviews),
   and never touch unrelated active workspaces.
4. **Local commits only until owner approves.** Workers commit cleanly on
   their feature branch. They **never** `git push`, merge to `main`, deploy,
   publish packages, or post externally unless the owner explicitly approves.
5. **Independent blind review before shipping.** A separate read-only reviewer
   worker in its own child worktree — with zero shared chat history from the
   author — audits the diff adversarially and returns a structured `PASS` /
   `BLOCK` verdict with `file:line` P0/P1/P2 findings.
6. **Item-driven truth.** Orca Items (`orca bot item`) hold live state, not
   chat scrollback. Mark an item `in-progress` only while a worker is actively
   running; switch to `needs-you` when an owner decision is required; attach
   full review reports as files rather than pasting giant dumps into chat.

## Role and model-tiering architecture

```text
Owner / Bot Chat (Portfolio Coordinator)
  Owns priorities, Orca Items, approvals, cross-project oversight
  │
  ├──► Project Lead Worker (--model gemini-pro-orchestrator-neon | gemini-4-neon)
  │      Worktree: --worktree new-top-level --repo <project> (default for MVPs/builds)
  │      Owns architecture, decomposition, integration, final verification
  │      └──► Subagents via invoke_subagent (Gemini Helium / gemini-helium)
  │             Parallel research, modular coding, tests, docs
  │
  ├──► Routine / Surgical Worker (--model gemini-helium)
  │      Worktree: --worktree new-top-level --repo <project> (or new-child for throwaway chores)
  │      Targeted bugfixes, small PR cleanups, doc updates, straightforward tasks
  │
  └──► Independent Blind Reviewer (--worktree new-child --repo <project>)
         Read-only; zero shared chat history from authoring worker
         Adversarial security, concurrency, IaC & prod-readiness audit -> PASS | BLOCK
```

| Role | Default agent / model | Owns | Must NOT do |
|---|---|---|---|
| **Portfolio Coordinator** | Owner / Bot Chat | Priorities, `orca bot item` lifecycle, owner decisions, dispatching & synthesizing | Edit repo code directly; flood context with raw logs/diffs; push/merge/deploy |
| **Project Lead Worker** | `--agent antigravity --model gemini-pro-orchestrator-neon` (or `--model gemini-4-neon`) | One project worktree; design, task slicing, integration, DoD verification, local commit | Burn Neon quota on repetitive edits/tests/scans when Helium subagents fit; push/merge/deploy |
| **Subagent (under Lead)** | `invoke_subagent` with `Gemini Helium` (`gemini-helium`) | Modular code changes, unit/integration tests, docs, parallel read-only exploration | Push/merge/deploy; touch files outside assigned scope |
| **Routine / Surgical Worker** | `--agent antigravity --model gemini-helium` | Small bugfixes, PR cleanups, doc tweaks, isolated well-scoped tasks | Expand scope into unrequested refactors; push/merge/deploy |
| **Blind Reviewer Worker** | Separate worker in `--worktree new-child` (no author chat history) | Adversarial diff/security/concurrency/IaC audit; `PASS` or `BLOCK` report with `file:line` findings | Modify production files; accept author's claims without checking code/tests; inherit author context |

> **Quota guard:** Never downgrade from Neon to `gemini-4-carbon` expecting
> Helium-level cost — both Neon and Carbon are frontier paid tiers. Use
> `gemini-helium` for cost-efficient execution and parallel subagents.

### Two-Tier Graduation Rule: Project Lead vs. Dedicated Project Bot

Start every project as a **Project Lead worker** under its own top-level
worktree. Only graduate it to a **Dedicated Project Bot** (`orca bot create`)
once it earns persistent operational overhead — avoiding extra cross-bot relay
tokens during early validation.

| Tier | Role & Lifecycle | Workspace & State | Communication | When to use |
|---|---|---|---|---|
| **Tier 1 — Project Lead (Worker)** | Repo worktree Tech Lead for a feature, prototype, or MVP | `--worktree new-top-level --repo <project>` (use `new-child` only for quick, throwaway one-off chores) | Direct 1-hop coordinator ↔ Lead (zero extra relay quota) | Default for ~90% of projects: MVPs, prototypes, active builds, experiments |
| **Tier 2 — Dedicated Project Bot** | Long-lived GM / PM owning ongoing operations | Dedicated bot with its own `SOUL.md` / `MEMORY.md`, Items, and Automations | Cross-bot mail (`orca orchestration send --to bot:<name>`) | Only after a project is validated/live with paying users, or requires ongoing ops, PR monitoring, or customer workflows |

## End-to-end cowork workflow

1. **Frame with an Orca Item.** Before dispatching, check existing items
   (`orca bot item list --link <ref>`) so you update rather than duplicate.
   Create or update the item with clear `title`, `description`, and
   `done-means`.
2. **Pick the lowest tier that fits.**
   - Architectural / multi-module feature → Project Lead (`gemini-pro-orchestrator-neon` or `gemini-4-neon`), with explicit instructions to delegate modular coding, tests, docs, and parallel searches to `Gemini Helium` subagents (`invoke_subagent`).
   - Targeted bugfix / docs / cleanup → Routine worker (`gemini-helium`).
3. **Dispatch in an isolated worktree.** Write multi-line specs to a file and
   launch with `--spec-file`, `--worktree new-top-level --repo <project>`
   (default for MVPs, prototypes, and active builds; reserve
   `--worktree new-child` for quick throwaway chores), and `--item <n>`
   (linking the worker automatically updates the item).
4. **Enforce Definition of Done (DoD) before reporting.** Every authoring
   worker must verify and report exact command results before returning
   `worker_done`:
   - Zero lint errors (project linter/formatter clean)
   - Strict typecheck passing (e.g. `pyright`, `tsc --noEmit`, `mypy --strict`)
   - Full relevant unit & integration test suite passing
   - IaC / config validation passing (when applicable, e.g. `terraform validate`, `helm lint`, schema checks)
   - Live smoke check executed against the real path (or explicit blocker noted if environment lacks access)
   - Clean local commit on the feature branch (no push, no merge to `main`, no deploy)
5. **Run the Blind Review → Fix → Re-Verify loop.**
   - Spawn an independent reviewer in a fresh `--worktree new-child` pointed
     at the exact branch/commit under review. Pass only the task contract,
     commit/diff reference, and audit rubric — **never** the authoring worker's
     chat transcript or rationalizations.
   - Require a structured verdict (`PASS` or `BLOCK`) plus `file:line` findings
     grouped by `P0` (critical/blocker), `P1` (must fix before merge), and
     `P2` (non-blocking follow-up).
   - If `BLOCK` (any `P0` or `P1`): send the findings back to the authoring
     worker via `orca orchestration send --to dispatch:<author-dispatch-id> --body-file <findings.md> --item <n>`
     (reopening the owned worker preserves its branch context).
   - After fixes are committed and DoD re-passes, re-run the blind reviewer
     until the verdict reaches **`0 P0` and `0 P1` (`PASS`)**.
6. **Attach reports and gate external actions.**
   - Attach full review reports to the item via `orca bot item comment <n> --text '...' --file <report.md>`.
   - Move the item to `needs-you` whenever owner approval is needed (push,
     PR/merge to `main`, deploy, spending money, external communication), or
     `waiting` when blocked on an external dependency. Keep `in-progress`
     strictly for active worker execution.
   - Close with `orca bot item done <n>` only once `done-means` is met.

## Worktree hygiene & safety guardrails

- **Use the right worktree placement.** Default to `--worktree new-top-level --repo <project>` for MVPs, prototypes, and active builds so worktrees sit cleanly under their own repo instead of cluttering the coordinator bot's sidebar. Reserve `--worktree new-child` for quick, throwaway one-off chores and ephemeral read-only blind reviews. Never run two authoring workers in the same workspace, and never modify unrelated active workspaces or dirty checkouts belonging to the user.
- **Reopen owned workers cleanly.** To continue work on the same branch/task,
  use `orca orchestration send --to dispatch:<id>` (with `--item <n>` when the
  worker already settled so its follow-up report stays linked to the item).
- **Hard stop on external actions.** Default permission boundary for every
  worker and reviewer:
  - Allowed: read, edit inside own child worktree, run local tests/builds/linters, commit locally on own feature branch.
  - Forbidden without explicit owner approval: `git push`, PR creation/merge, merging to `main`, cloud/prod deploys, destructive migrations, paid API spikes, sending emails/messages, posting comments externally.
- **Quote safely.** Single-quote `--body`, `--subject`, `--question`, and
  `--note` in POSIX shells so backticks and `$()` stay literal. For any
  multi-line prompt or report, write it to a file and pass `--spec-file` or
  `--body-file` (or `-` for stdin).

## Quick command reference

```bash
# 1. Start a Project Lead worker (default: new-top-level under project repo; delegates to Helium subagents)
orca orchestration worker-start \
  --spec-file /path/to/lead-spec.md \
  --task-title 'Implement billing webhook handler' \
  --worktree new-top-level \
  --repo name:<project> \
  --agent antigravity \
  --model gemini-pro-orchestrator-neon \
  --item <n> \
  --json

# 2. Start a Helium-first routine / surgical worker (use new-child only for quick throwaway chores)
orca orchestration worker-start \
  --spec-file /path/to/fix-spec.md \
  --task-title 'Fix CSV export header escaping' \
  --worktree new-top-level \
  --repo name:<project> \
  --agent antigravity \
  --model gemini-helium \
  --item <n> \
  --json

# 3. Start an independent Blind Reviewer in a separate child worktree
orca orchestration worker-start \
  --spec-file /path/to/blind-review-spec.md \
  --task-title 'Blind review: billing webhook handler' \
  --worktree new-child \
  --repo name:<project> \
  --agent antigravity \
  --model gemini-4-neon \
  --base-branch <feature-branch> \
  --item <n> \
  --json

# 4. Continue / send fix instructions to an owned worker
orca orchestration send \
  --to dispatch:<dispatch-id> \
  --subject 'Fix P0/P1 findings from blind review' \
  --body-file /path/to/review-findings.md \
  --item <n> \
  --json

# 5. Track status & attach review report to the Orca Item
orca bot item comment <n> \
  --text 'Blind review passed (0 P0, 0 P1). Ready for owner push/merge decision.' \
  --file /path/to/review-report.md \
  --json

orca bot item set <n> \
  --status needs-you \
  --ask 'Approve pushing feature branch and opening PR?' \
  --option 'Approve push & PR | Push branch and open PR for review' \
  --option 'Hold locally | Keep commit on local branch only' \
  --recommended 1 \
  --json
```

## Reference files

- `references/command-templates.md` — copy-ready worker spec templates (Project Lead, Helium surgical, Blind Reviewer), follow-up mail patterns, shell quoting rules, and Orca Item lifecycle examples
- `references/review-and-dod.md` — adversarial blind-review audit rubric (security, concurrency, IaC, prod-readiness), P0/P1/P2 severity definitions, structured verdict template, and stack-specific DoD checklist

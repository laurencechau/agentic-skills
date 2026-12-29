# agentic-skills

A cross-agent collection of [Agent Skills](https://agentskills.io/) compatible with Claude Code, Codex, Antigravity, Cursor, Gemini CLI, OpenCode, and other tools supporting `SKILL.md`.

## Skills

| Skill | Use for |
|---|---|
| `beautiful-python` | Idiomatic, typed, modern (3.14+) Python — any project |
| `trading-systems` | Market data, orders, risk, backtesting, trading dashboards |
| `quant-research` | Alpha/factor research: IC, neutralization, costs, deflated Sharpe, PBO; crypto, on-chain, equities |
| `data-analysis` | polars + plotly + marimo analysis, statistics, charts |
| `hotmail` | Safe Hotmail / Outlook.com read, search, organize, and draft CLI via Microsoft Graph API (no send, soft-delete only) |
| `orca-project-cowork` | Multi-project Orca cowork: Neon Lead / Helium-first tiering, `new-top-level` default & Two-Tier Graduation, blind reviews, Orca Items |
| `money-making-research` | Empirical side-income & micro-SaaS discovery, primary-source kill-filters, tax/cost red-teaming, 8-pillar operating blueprints |

`trading-systems` and `data-analysis` build on `beautiful-python`; `quant-research` builds on `data-analysis` and `beautiful-python`.

## Layout

```text
skills/
  <skill-name>/
    SKILL.md            # frontmatter: name, description; concise instructions
    references/*.md     # optional on-demand reference docs
    scripts/*           # optional helper scripts (PEP 723 uv-runnable Python)
```

## Install

### With the Skills CLI (all installed agents at once)

```bash
# Install all skills globally
npx skills add laurencechau/agentic-skills -g

# Or install a single skill
npx skills add laurencechau/agentic-skills --skill beautiful-python -g
```

### Manual symlinks

Link any skill directory into the shared `~/.agents/skills/` folder (and agent-specific skill directories if they don't already link there):

```bash
ln -s /path/to/agentic-skills/skills/beautiful-python ~/.agents/skills/beautiful-python
```

## Add a new skill

1. Create `skills/<name>/SKILL.md` with YAML frontmatter (`name` matching the directory name, and a trigger-rich `description`).
2. Add optional detailed docs under `skills/<name>/references/*.md` and runnable scripts under `skills/<name>/scripts/`.
3. Add the skill to the table in this `README.md`.

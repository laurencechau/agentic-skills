---
name: data-analysis
description: How to analyze data in Python rigorously and reproducibly — loading and cleaning datasets, exploratory analysis, aggregation, statistics, time series, and charts — using polars, plotly and marimo notebooks. Use this skill whenever the user wants to explore, summarize, clean, join, compare, chart or draw conclusions from data (CSV, Excel, Parquet, JSON, SQL tables, logs, exports), asks "what does this data show", wants a notebook, report or visualization, or works with dataframes in polars or pandas — even if they don't say "analysis". Use it together with the beautiful-python skill for code style.
---

# Data analysis

Good analysis is a chain of small, checkable steps from a question to a
conclusion someone can trust. The most common failures aren't code errors —
they're silent ones: a join that duplicated rows, nulls that vanished from
an average, a time zone shift, a chart whose axis exaggerates a change, a
"significant" result from testing twenty things. This skill makes each step
visible and verified.

Default stack (follow the project's existing choices if it has them):
**polars** for data, **plotly** for charts, **marimo** for notebooks,
**uv** to manage dependencies. Trading signal / alpha research has its own skill, `quant-research`,
which builds on this one. Write code in the `beautiful-python` style,
with the verification depth described below.

## Workflow

1. **Pin down the question.** What decision or claim will this support?
   What would change the answer? Restate it in one sentence before touching
   data; if it's ambiguous, ask.
2. **Load with an explicit schema** and look before transforming: shape,
   schema, `glimpse()`, `describe()`, null counts, a sample of rows,
   value counts of key categoricals. Note the grain: what does one row
   represent?
3. **Validate assumptions** with assertions, not eyeballs: uniqueness of
   keys, expected ranges, no unexpected nulls, row counts before and after
   every join and filter (see `references/cleaning.md`).
4. **Clean in a pipeline of named steps**, never by editing the raw file.
   Raw data stays immutable; derived data is reproducible from code.
5. **Explore broadly, then focus.** Distributions before averages; segment
   by the obvious dimensions; look for outliers and data errors before
   conclusions.
6. **Quantify uncertainty.** Sample sizes next to every rate; confidence
   intervals or bootstrap for comparisons; effect sizes, not just p-values
   (`references/statistics.md`).
7. **Visualize to answer the question**, one message per chart, honest
   axes, labeled units (`references/visualization.md`).
8. **Report**: the answer first, then evidence, caveats and what was
   excluded. Include numbers with sensible precision and their *n*.

Scale the ceremony to the request: a quick "how many X per Y" deserves a
short script and a table, not a notebook with twelve charts.

## Verification depth

Spend effort on the analysis being *right*, not on polishing throwaway
code. Match the checks to what will happen to the code:

- **One-off analysis or answer to a question** (the default): readable
  code with type hints on functions, `uvx ruff check --fix` + `uvx ruff format`,
  and in-script assertions on the data. Skip pyright, tests and project
  scaffolding, and don't load `beautiful-python` reference files — its
  `SKILL.md` principles are enough.
- **Notebooks someone will open**: additionally `uvx marimo check` and a
  sandboxed `marimo export html` to prove every cell runs.
- **Reusable pipelines or modules** (scheduled jobs, shared code, anything
  imported elsewhere): the full `beautiful-python` workflow — pyright,
  pytest, project layout.

Data validation is never optional: the asserts on keys, ranges, nulls and
row counts are what make the numbers trustworthy, at every depth.

## Core rules

- **Vectorize.** Express transformations as column expressions; Python
  loops over rows (`iter_rows`, `map_elements`, pandas `iterrows`/`apply`)
  are a last resort.
- **Lazy by default for files**: `pl.scan_parquet` / `scan_csv` →
  transformations → `.collect()`.
- **Explicit dtypes**: dates as `Date`/`Datetime` (time-zone aware),
  categories as `Enum`/`Categorical`, money as `Decimal` when exactness
  matters, IDs as strings (leading zeros!).
- **Count rows across every join and filter**; assert join cardinality.
- **Nulls are information**: decide per column whether null means zero,
  unknown, or not applicable — and say what you did.
- **Reproducible**: inline dependencies or `uv.lock`, seeded randomness
  (`np.random.default_rng(42)`), data paths relative to the project, no
  hidden notebook state.
- **Don't overclaim**: correlation isn't causation; a pattern in one
  segment may reverse in aggregate (Simpson's paradox); a dashboard metric
  isn't an experiment.

## Delivering results

- Scripts for repeatable pipelines (`uv run analysis.py`), marimo notebooks
  for exploration and interactive reports (`references/notebooks.md`).
- Tables: sorted by what matters, readable column names, units, rounded
  for reading (keep full precision in the data).
- Save derived datasets as Parquet; charts as HTML (interactive) or PNG/SVG
  for documents.

## Reference files

- `references/polars.md` — polars idioms: loading, expressions, group-by, joins, windows, reshaping, pandas interop, performance
- `references/cleaning.md` — inspection checklist, validation asserts, nulls, duplicates, types, text, outliers, join pitfalls
- `references/statistics.md` — descriptive stats, comparisons and tests, bootstrap, correlation, regression, common traps
- `references/time-series.md` — time zones, resampling, rolling windows, gaps, seasonality, as-of joins
- `references/visualization.md` — choosing charts, plotly express patterns, honest design, accessibility, export
- `references/notebooks.md` — marimo: reactive notebooks as `.py` files, UI elements, sandboxed dependencies, apps and exports

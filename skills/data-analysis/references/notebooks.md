# Notebooks with marimo

marimo notebooks are plain Python files with reactive cells: when a value
changes, every cell that depends on it reruns. That removes the classic
notebook problems — hidden state, out-of-order execution, unreadable git
diffs.

## Running

```bash
uvx marimo edit --sandbox analysis.py     # edit; dependencies isolated per notebook
uvx marimo run analysis.py                # serve as a read-only app
uvx marimo export html analysis.py -o analysis.html
python analysis.py                        # it's a script, too
```

`--sandbox` installs the notebook's inline dependencies (PEP 723 header)
into an isolated environment, so the notebook carries its own requirements:

```python
# /// script
# requires-python = ">=3.14"
# dependencies = ["marimo", "polars", "plotly[express]"]   # px needs numpy
# ///
```

Verify a notebook headlessly before handing it over: run
`uvx marimo check analysis.py` and
`uvx marimo export html --sandbox analysis.py -o /tmp/check.html` — the export
executes every cell and surfaces missing dependencies.

In a uv project, add marimo as a dev dependency and use
`uv run marimo edit notebooks/analysis.py` instead.

## Structure

```python
import marimo

app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import polars as pl
    import plotly.express as px
    return mo, pl, px


@app.cell
def _(pl):
    orders = pl.read_parquet("data/clean/orders.parquet")
    return (orders,)


@app.cell
def _(mo, orders):
    region = mo.ui.dropdown(options=sorted(orders["region"].unique()), label="Region")
    region
    return (region,)


@app.cell
def _(orders, pl, px, region):
    subset = orders.filter(pl.col("region") == region.value) if region.value else orders
    px.histogram(subset, x="amount", nbins=50, template="plotly_white")
    return


if __name__ == "__main__":
    app.run()
```

- Each global name is defined in exactly one cell; marimo uses these
  definitions to build the dependency graph. Prefix cell-local temporaries
  with `_` (`_tmp`).
- Don't mutate objects defined in other cells (e.g. appending to a list
  from another cell) — marimo can't track mutation. Create new values
  instead (polars is immutable by default, which fits well).
- The last expression of a cell is its output: a DataFrame renders as an
  interactive table, a plotly figure as a chart, `mo.md(f"...")` as text.
- Order cells as a narrative: question → data → checks → analysis →
  conclusion. Use `mo.md` cells for headings and findings.

## Interactivity

- UI elements: `mo.ui.dropdown`, `slider`, `date_range`, `multiselect`,
  `text`, `checkbox`, `table` (row selection), `mo.ui.plotly(fig)`
  (point/box selection). Read with `.value` in another cell; changes rerun
  dependents automatically.
- Expensive cells: cache with `@mo.cache` or keep heavy loading in its own
  cell so UI changes don't reload data.
- `mo.ui.run_button()` + `mo.stop(not button.value)` to gate expensive
  computations.
- Layout: `mo.hstack`, `mo.vstack`, `mo.ui.tabs`, `mo.accordion`.

## From notebook to pipeline

Keep reusable logic (loading, cleaning, metrics) in a regular module
(`src/<pkg>/…`) imported by the notebook and by scripts/tests. The
notebook is for exploration and presentation; the module is tested code.

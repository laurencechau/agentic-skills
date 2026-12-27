# Visualization with plotly

A chart should answer one question at a glance. Decide the message, then
pick the chart.

## Choosing a chart

| Question | Chart |
|---|---|
| Change over time | line (`px.line`); area only for parts of a whole |
| Compare categories | horizontal bar, sorted by value (`px.bar(orientation="h")`) |
| Distribution | histogram, box/violin, ECDF (`px.histogram`, `px.box`, `px.ecdf`) |
| Relationship | scatter (`px.scatter`), with trendline if helpful |
| Part of whole | stacked bar; pie only for 2–4 parts |
| Many series | small multiples (`facet_col`, `facet_row`) instead of 12 colored lines |
| Exact values | a table, not a chart |

## plotly express patterns

```python
import plotly.express as px          # dependency: "plotly[express]" (pulls in numpy)

fig = px.line(
    daily,                      # polars DataFrame works directly
    x="date", y="revenue", color="region",
    title="Revenue grew in all regions except North since March",
    labels={"revenue": "Revenue (EUR)", "date": ""},
    template="plotly_white",
)
fig.update_yaxes(rangemode="tozero", tickformat=",.0f")
fig.update_layout(hovermode="x unified", legend_title_text="")
```

- Data in long format; map columns to `x`, `y`, `color`, `facet_col`.
- Title states the takeaway, not just the metric name.
- `labels=` for human-readable axis names with units.
- `hover_data` for extra context instead of cluttering the chart.
- `fig.add_hline` / `add_vrect` / `add_annotation` to mark targets,
  events or periods.
- `px.scatter(..., trendline="ols")` needs statsmodels.

## Honest design

- Bar charts start at zero. Line charts may zoom, but label the axis and
  don't exaggerate small changes.
- Same scale when comparing panels (facets share axes by default — keep
  it unless there's a reason).
- Log scale for data spanning orders of magnitude — and say so in the
  axis label.
- Show uncertainty: error bars, CI bands (`error_y`, or a filled band via
  `go.Scatter(fill="tonexty")`).
- Show *n* where small samples could mislead.
- Sort categories meaningfully (by value, or natural order) — not
  alphabetically by default.

## Accessibility and readability

- Colorblind-safe qualitative palettes (`px.colors.qualitative.Safe`);
  sequential palettes (`viridis`) for magnitudes; diverging only around a
  meaningful midpoint.
- Don't encode meaning by color alone; use direct labels where possible.
- Limit to ~5 colors; group the rest into "Other" or use facets.
- Readable number formats: thousands separators, sensible precision,
  units (`tickformat=",.0f"`, `".1%"`).

## Export

- Interactive: `fig.write_html("report/revenue.html", include_plotlyjs="cdn")`.
- Static (documents, slides): `fig.write_image("revenue.png", scale=2)`
  (requires `kaleido`).
- In marimo, return the figure from a cell or wrap with `mo.ui.plotly(fig)`
  to make selections reactive.

# Time series

## Time zones and types

- Store and compute in UTC (`pl.Datetime("us", "UTC")`); convert to a local
  zone only for calendar logic and display:
  `pl.col("ts").dt.convert_time_zone("Europe/Berlin")`.
- Naive timestamps from files: decide what zone they're in and attach it
  explicitly (`dt.replace_time_zone("Europe/Berlin")`), then convert to UTC.
- DST: local days can be 23 or 25 hours; daily buckets in local time must
  be computed after converting.
- `Date` for calendar days, `Datetime` for instants; epoch ints converted
  with `pl.from_epoch(col, time_unit="ms")`.

## Regularizing and resampling

```python
daily = (
    df.sort("ts")
    .group_by_dynamic("ts", every="1d", label="left", closed="left")
    .agg(value=pl.col("value").sum(), n=pl.len())
)
```

- Sort by time before any time-based operation.
- Be explicit about bucket labels and closed sides.
- Missing periods don't appear after group-by — make gaps explicit with
  `upsample` or a join against a full date range, then decide: zero,
  forward fill (`fill_null(strategy="forward")`), or null.
- Aggregation must match the measure: sum for flows (sales), last for
  levels (balance, inventory), mean/max for rates.

## Rolling and cumulative

```python
df.with_columns(
    ma_7d=pl.col("value").rolling_mean_by("ts", window_size="7d"),
    cum=pl.col("value").cum_sum(),
    pct_change=pl.col("value").pct_change(),
    yoy=pl.col("value") / pl.col("value").shift(52) - 1,   # weekly data
)
```

- Time-based windows (`rolling_*_by` with `"7d"`) handle irregular
  spacing; row-count windows assume regular data.
- Rolling windows look backward by default — never use centered windows or
  `shift(-k)` for anything that pretends to predict.
- Per-entity series: add `.over("entity")`.

## Seasonality and comparison

- Compare like with like: same weekday, same period last year, adjust for
  holidays and number of days in the month.
- Decompose (trend / seasonality / residual) with
  `statsmodels.tsa.seasonal.STL` when seasonality matters.
- Index series to a base period (`value / first_value * 100`) to compare
  growth across different scales.

## Aligning series

- `join_asof` to attach the latest known value at each timestamp (e.g.
  exchange rate at transaction time), with `tolerance` to avoid stale
  matches.
- Aggregate both series to a common frequency before correlating.

## Forecasting and evaluation

- Split by time, never randomly; evaluate with rolling-origin (walk-forward)
  validation.
- Always compare against naive baselines (last value, seasonal naive).
- Report error in interpretable units (MAE, MAPE with care near zero).

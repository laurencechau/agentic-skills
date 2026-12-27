# Inspecting, validating, and cleaning data

## First look checklist

```python
df.shape
df.schema
df.glimpse()
df.describe()                       # count, nulls, mean, std, min, quartiles, max
df.null_count()
df.sample(10, seed=0)
df["category"].value_counts(sort=True)
df.select(pl.all().n_unique())
```

Answer before going further:
- **Grain**: what is one row? (one order? one order line? one event?)
- **Keys**: which columns uniquely identify a row? Verify:
  `assert df.select(pl.struct("order_id", "line").is_duplicated().any()).item() is False`.
- **Coverage**: date range, number of entities, gaps.
- **Units and currencies**: cents or dollars? UTC or local? per day or
  cumulative?

## Validate with assertions

Turn expectations into code that fails loudly:

```python
def check_orders(df: pl.DataFrame) -> pl.DataFrame:
    assert df["order_id"].is_unique().all(), "duplicate order_id"
    assert df["amount"].min() >= 0, "negative amounts"
    assert df["created_at"].null_count() == 0, "missing timestamps"
    return df

orders = load_orders().pipe(check_orders)
```

For larger projects, `pandera` (supports polars) declares schemas with
checks. Log row counts at each pipeline step.

## Nulls

- Find out *why* values are missing (not collected, not applicable,
  failed parse) before choosing: drop, fill with 0, fill with a sentinel,
  impute, or keep as null.
- Aggregations skip nulls silently: `mean()` over a half-null column is the
  mean of the other half. Report how many were excluded.
- Distinguish null, NaN (float), empty string and placeholder values
  (`"N/A"`, `-999`, `1900-01-01`) — normalize them to null on load.

## Duplicates

- Exact duplicates: `df.is_duplicated()` / `df.unique()`.
- Key duplicates with differing values are data conflicts — inspect them;
  choose a rule (latest by timestamp, highest priority source) and document
  it: `df.sort("updated_at").unique(subset="id", keep="last")`.

## Types and text

- Parse dates with explicit formats (`str.to_datetime("%d.%m.%Y %H:%M")`)
  and attach time zones deliberately.
- Normalize text keys before joining: strip, case-fold, unify Unicode
  (`str.normalize("NFKC")`) — and count how many keys changed.
- Numbers stored as text with thousand separators or currency symbols:
  strip explicitly, then cast with `strict=True` so bad values raise.
- Categoricals: map variants (`"USA"`, `"U.S."`, `"United States"`) with an
  explicit mapping table and `replace_strict` (unmapped values error).

## Outliers

Don't delete outliers by rule of thumb. Look at them: are they errors
(negative ages, test accounts, unit mix-ups) or real extremes? Fix or
exclude errors with a stated reason; keep real extremes and use robust
statistics (median, IQR, trimmed means) or log scales.

## Join pitfalls

- Duplicate keys multiply rows — use `validate=` and compare counts.
- Mismatched key types or formatting silently produce nulls in left joins —
  check the unmatched share with an anti join.
- Time-based joins need `join_asof`, not exact equality.

## Keep a cleaning log

Each cleaning decision (rows dropped, values mapped, filters applied) goes
into the code with a comment and into the final report's caveats, with
counts: "Excluded 312 test orders (0.4%)."

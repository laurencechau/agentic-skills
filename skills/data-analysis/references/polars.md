# polars idioms

## Contents

1. Loading and saving
2. Expressions
3. Group-by and aggregation
4. Joins
5. Window functions
6. Reshaping
7. pandas interop
8. Performance

---

## 1. Loading and saving

```python
import polars as pl

lf = pl.scan_csv(
    "data/raw/orders.csv",
    schema_overrides={"customer_id": pl.String, "amount": pl.Decimal(12, 2)},
    try_parse_dates=True,
)
df = pl.read_excel("data/raw/budget.xlsx", sheet_name="2026")
lf = pl.scan_parquet("data/clean/events/*.parquet")        # globs, hive partitions
df = pl.read_database_uri("SELECT * FROM sales", uri)      # SQL sources
df.write_parquet("data/clean/orders.parquet", compression="zstd")
```

- Prefer Parquet for anything you'll read twice: typed, compressed, fast.
- `scan_*` returns a `LazyFrame`; polars pushes filters and column
  selection into the scan. `df.lazy()` turns an in-memory frame lazy.
- IDs and codes as `pl.String` — numeric inference drops leading zeros.

## 2. Expressions

```python
result = (
    df
    .filter(pl.col("status") == "paid", pl.col("amount") > 0)
    .with_columns(
        month=pl.col("created_at").dt.truncate("1mo"),
        amount_eur=pl.col("amount") * pl.col("fx_rate"),
        size=pl.when(pl.col("amount") >= 1000).then(pl.lit("large")).otherwise(pl.lit("small")),
    )
    .select("customer_id", "month", "amount_eur", "size")
)
```

- Build pipelines with method chaining; name new columns with keyword
  arguments (`with_columns(name=expr)`).
- `pl.col("a", "b")`, `pl.col(pl.Float64)`, `pl.selectors` (`cs.numeric()`,
  `cs.starts_with("q_")`) to target several columns.
- `.str` (`contains`, `to_lowercase`, `strip_chars`, `to_datetime`),
  `.dt` (`year`, `truncate`, `convert_time_zone`), `.list`, `.struct`
  namespaces instead of `map_elements`.
- `pl.when/then/otherwise` for conditional columns; `replace` /
  `replace_strict` for mappings.

## 3. Group-by and aggregation

```python
summary = (
    df.group_by("region", "month")
    .agg(
        orders=pl.len(),
        revenue=pl.col("amount_eur").sum(),
        median_order=pl.col("amount_eur").median(),
        customers=pl.col("customer_id").n_unique(),
    )
    .sort("region", "month")
)
```

- Always report counts (`pl.len()`) alongside averages and rates.
- `group_by(..., maintain_order=True)` only when order matters (it's slower).
- `group_by_dynamic("ts", every="1w")` for calendar buckets on time columns.

## 4. Joins

```python
joined = orders.join(customers, on="customer_id", how="left", validate="m:1")
```

- `validate="1:1" | "m:1" | "1:m"` makes polars raise if keys aren't as
  unique as you assume — use it on every join.
- Check row counts before and after; a left join that grows rows means
  duplicate keys on the right.
- `how="anti"` to find unmatched keys (and report them); `how="semi"` to
  filter.
- `join_asof` for "latest value at or before this time" (requires sorted
  keys; use `by=` for per-group matching and `tolerance=`).
- Join keys must have identical dtypes; cast explicitly first.

## 5. Window functions

```python
df.with_columns(
    share=pl.col("revenue") / pl.col("revenue").sum().over("region"),
    rank=pl.col("revenue").rank("dense", descending=True).over("region"),
    prev=pl.col("revenue").shift(1).over("customer_id", order_by="month"),
    rolling_7d=pl.col("value").rolling_mean_by("date", window_size="7d"),
)
```

`.over()` computes per-group values without collapsing rows — the polars
equivalent of SQL window functions.

## 6. Reshaping

- Long → wide: `df.pivot(on="metric", index="date", values="value")`.
- Wide → long: `df.unpivot(index="date", variable_name="metric", value_name="value")`.
- Keep data **long (tidy)** for analysis and plotting; pivot only for
  presentation tables.
- `explode` for list columns; `unnest` for struct columns.

## 7. pandas interop

Convert at the boundary when a library needs pandas (statsmodels,
some plotting): `df.to_pandas()` / `pl.from_pandas(pdf)`. Plotly accepts
polars DataFrames directly. When working in an existing pandas codebase,
apply the same rules: vectorize, explicit dtypes, `.loc` for assignment
(never chained indexing), avoid `inplace=True`, copy-on-write mode.

## 8. Performance

- Lazy + `collect()`; inspect plans with `lf.explain()`.
- Select only needed columns early; filter early.
- `pl.Enum` for low-cardinality strings.
- For larger-than-memory data: `scan_parquet(...).collect(engine="streaming")`
  or `sink_parquet`. DuckDB is a good companion for SQL over Parquet.
- Don't call `.collect()` inside loops; build one query.

# Signal research

## Contents

1. Panel layout and forward returns
2. Signal construction and normalization
3. Neutralization
4. Information coefficient
5. Decay and horizon
6. Quantile portfolios
7. Turnover and autocorrelation
8. From signal to portfolio
9. Combining signals
10. Capacity and crowding

---

## 1. Panel layout and forward returns

Work on a long panel: one row per `(ts, asset)` with point-in-time inputs.

```python
panel = (
    bars.sort("asset", "ts")
    .with_columns(
        ret_1=pl.col("close").pct_change().over("asset"),
        fwd_ret_1=(pl.col("close").shift(-1) / pl.col("close") - 1).over("asset"),
        fwd_ret_5=(pl.col("close").shift(-5) / pl.col("close") - 1).over("asset"),
    )
)
```

- Forward returns are **labels only** — the single place `shift(-k)` is
  allowed. Keep them in columns named `fwd_*` and never feed them into
  signal code.
- Define the return precisely: from the price at which you could actually
  trade *after* the signal is known (next open, next bar's VWAP, or
  `close` + one bar delay), not the close the signal was computed on.
- Crypto perps: include funding in the forward return for positions held
  across funding times; equities: use total returns (dividends) and
  delisting returns.
- Excess returns: subtract the cross-sectional mean (or a benchmark such
  as BTC / the market) when studying relative signals.
- Missing forward returns (asset delisted) are information — use the
  delisting/terminal return when known, don't drop silently.

## 2. Signal construction and normalization

- Signals are pure functions of point-in-time data:
  `def momentum_30d(panel: pl.LazyFrame) -> pl.LazyFrame`.
- Lag inputs explicitly to their availability time (`shift(1)` per asset
  when a value becomes known only at the end of its bar).
- Cross-sectional normalization per timestamp:
  - **rank** to [0, 1] or [-0.5, 0.5]: robust default
  - **z-score** after winsorizing (`clip` at the 1st/99th percentile, or ±3σ)
- Require a minimum cross-section size per timestamp (e.g. ≥ 20 assets);
  drop timestamps below it rather than computing noisy ranks.

```python
signal = (
    pl.col("raw")
    .clip(pl.col("raw").quantile(0.01).over("ts"), pl.col("raw").quantile(0.99).over("ts"))
    .rank()
    .over("ts")
    / pl.len().over("ts")
    - 0.5
)
```

## 3. Neutralization

A signal often "works" only because it's a disguised bet on something
known: market beta, size, sector, liquidity, volatility, or (crypto) BTC
beta and exchange listing age.

- **Group demeaning**: `sig - sig.mean().over("ts", "sector")`.
- **Regression residual**: per timestamp, regress the signal on exposures
  (beta, log market cap, volatility, sector dummies) and keep residuals.
- Report IC of the raw and the neutralized signal; if the edge disappears
  after neutralization, it was the known factor.
- Check correlation with standard factors (momentum, reversal, size,
  value, low-vol, carry) and with existing signals in the user's book.

## 4. Information coefficient

```python
ic = (
    panel.drop_nulls(["signal", "fwd_ret_5"])
    .group_by("ts")
    .agg(ic=pl.corr("signal", "fwd_ret_5", method="spearman"), n=pl.len())
    .filter(pl.col("n") >= 20)
    .sort("ts")
)
```

- **Rank IC** (Spearman) is the default: robust to outliers.
- Summaries: mean IC, IC std, **ICIR** = mean / std (per period), hit rate
  (% periods with IC > 0), t-stat.
- **Overlapping horizons** (5-day forward returns sampled daily) make IC
  observations autocorrelated — use a Newey–West t-stat with lags ≥ horizon
  − 1, or sample non-overlapping periods. `quant_stats.ic_summary` does
  this.
- Typical magnitudes: |mean IC| of 0.02–0.05 can be valuable for broad
  daily cross-sections; values above ~0.1 deserve suspicion of leakage.
- Plot cumulative IC over time: steady slope = consistent; one jump = an
  event, not a signal.

## 5. Decay and horizon

Compute IC for horizons 1, 2, 5, 10, 20 (bars or days) and for the signal
lagged by 0, 1, 2… periods. Decay tells you the natural holding period and
how much execution delay costs. A signal whose IC vanishes with one bar of
delay is unlikely to survive real execution.

## 6. Quantile portfolios

- Per timestamp, bucket assets into quantiles of the signal (5 or 10;
  fewer if the cross-section is small) and average forward returns per
  bucket (equal-weight, and liquidity-weighted as a check).
- Look for **monotonicity** across buckets, not just the top-minus-bottom
  spread; a result driven by one extreme bucket is fragile.
- Long-short spread (top − bottom) and long-only top-minus-universe are
  different products; crypto shorting may only be possible via perps, and
  some equities are hard to borrow.

## 7. Turnover and autocorrelation

- Signal autocorrelation: rank correlation of the signal with itself one
  period earlier. Low autocorrelation → high turnover → high costs.
- Portfolio turnover: Σ|w_t − w_{t−1}| / 2 per rebalance. Estimate cost per
  period as turnover × round-trip cost.
- Smoothing (EMA of the signal), rebalance bands and lower rebalance
  frequency trade a little IC for much lower turnover — test explicitly.

## 8. From signal to portfolio

- Weights: rank-proportional or z-score proportional, dollar-neutral if
  long-short, with caps per asset and liquidity-scaled position limits.
- Volatility scaling (inverse vol or target vol) changes risk, not
  information; report both raw and scaled.
- Execution timing: signal at bar close *t*, trade at *t+1* open/VWAP;
  never at the close used to compute the signal.
- Net PnL = gross − fees − spread/impact − funding/borrow; report all
  components.

## 9. Combining signals

- Check pairwise correlation of signals and of their PnLs first.
- Simple equal-weight (or ICIR-weighted) combinations of normalized
  signals are robust; optimized weights overfit unless fit strictly
  in-sample and validated out-of-sample.
- Orthogonalize a new signal against existing ones to measure its
  *incremental* value.

## 10. Capacity and crowding

- Capacity: position sizes vs average daily volume / order-book depth;
  costs grow roughly with √(trade size / volume) (square-root impact).
- Report performance for liquidity-filtered universes (e.g. top 50 by
  volume) — many crypto and small-cap equity edges live only in names you
  can't trade size in.
- Crowding: correlation with popular public factors; performance decay
  after a signal becomes widely known.

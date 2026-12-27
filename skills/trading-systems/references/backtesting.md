# Backtesting

A backtest is only useful if it would have been *possible* to trade that
way. Most impressive backtests are wrong, and the bugs all point in one
direction: too optimistic.

## Contents

1. Biases to eliminate
2. Engine design: event-driven vs vectorized
3. Fills, fees, slippage
4. Sharing code with live trading
5. Evaluation and overfitting
6. Metrics
7. Reproducibility

---

## 1. Biases to eliminate

- **Look-ahead bias**: using information not yet available at decision
  time. Common forms: signals computed from the bar's close but filled at
  that same close; indicators using `shift(-1)` or centered windows;
  normalizing with full-sample mean/std; using revised data or
  end-of-day values intraday. Rule: a decision at time *t* sees only data
  with timestamp < *t*, and fills happen after *t*.
- **Survivorship bias**: testing only instruments that exist today. Use
  point-in-time universes including delisted symbols.
- **Point-in-time data**: corporate actions, index membership and
  fundamentals as known at that date, not as later restated.
- **Data snooping**: trying many variants and reporting the best. Count
  the variants tried; reserve untouched out-of-sample data.

Write a test that fails on look-ahead: shift the future data randomly and
check that past decisions don't change.

## 2. Engine design

- **Vectorized** (polars/NumPy over whole columns): fast for research and
  simple signals. Be extra careful with alignment — lag signals explicitly
  (`pl.col("signal").shift(1)`) before multiplying by returns.
- **Event-driven** (replay events through the same strategy interface used
  live): slower, but models order lifecycle, partial fills, latency and
  risk checks, and catches look-ahead by construction. Use it before any
  strategy goes live.

```python
class Strategy(Protocol):
    def on_bar(self, bar: Bar, ctx: StrategyContext) -> Sequence[OrderIntent]: ...
    def on_fill(self, fill: Fill, ctx: StrategyContext) -> Sequence[OrderIntent]: ...
```

The engine owns the clock, data replay, simulated venue, risk checks and
accounting; the strategy only returns intents.

## 3. Fills, fees, slippage

- Market orders fill at the *next* available price plus slippage (spread
  crossing, size vs. available liquidity) — not at the signal bar's close.
- Limit orders fill only if price trades *through* the limit (touching is
  optimistic: queue position unknown); consider partial fills.
- Fees and funding (maker/taker, borrow, perpetual funding) per fill, in
  `Decimal`, from the venue's schedule.
- Model latency between decision and order arrival when trading on short
  horizons.
- Respect instrument rules (tick/lot rounding, min notional) — use the same
  rounding functions as live.

## 4. Sharing code with live trading

Strategy, risk checks, rounding and accounting are the same modules in
backtest, paper and live; only the clock, data source and venue adapter
change (injected through Protocols). If the backtest uses different code
paths, it is testing something else.

## 5. Evaluation and overfitting

- Split chronologically: in-sample for development, out-of-sample for
  confirmation; never shuffle time series.
- Walk-forward: re-fit on a rolling window, test on the next period, roll.
- Prefer few parameters; check that performance is stable across nearby
  parameter values (a sharp peak is overfit).
- Compare against simple baselines (buy-and-hold, random entries with the
  same turnover).
- Test across regimes (trend, range, high/low volatility) and after costs.

## 6. Metrics

Report after fees and slippage: total and annualized return, annualized
volatility, Sharpe (state the risk-free rate and annualization factor —
252 trading days, or 365 for 24/7 crypto), Sortino, max drawdown and its
duration, turnover, hit rate, average win/loss, exposure, number of trades.
A handful of trades is not evidence; show the trade count and, where
possible, confidence intervals (bootstrap).

## 7. Reproducibility

Pin data snapshots (versioned Parquet), code version, parameters and
random seeds per run; save results with that metadata. A backtest you can't
rerun can't be trusted.

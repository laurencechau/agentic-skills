---
name: quant-research
description: How to do rigorous quantitative and alpha research in Python — designing and testing trading signals and factors, IC / rank-IC analysis, quantile portfolios, neutralization, signal decay and turnover, transaction-cost-aware evaluation, and guarding against overfitting (deflated Sharpe, PBO, purged cross-validation). Covers crypto spot and perpetuals (funding, basis, delistings, exchange data quality), on-chain / DeFi data, and equities, at daily and intraday horizons. Use this skill whenever the user wants to research, test, evaluate or improve a trading idea, signal, factor, indicator or strategy edge — "does this signal work", "find alpha", "test this factor", "is this backtest real", "research funding-rate carry", "momentum in crypto" — even if they just say "idea" or "edge". Use with data-analysis (polars, statistics) and trading-systems (backtesting, production).
---

# Quant research

Alpha research is a search through noise, and the search itself manufactures
false discoveries. Every extra parameter, universe tweak and "let me try one
more variant" raises the odds that a great-looking result is luck. The job
of this skill is to keep the research honest: point-in-time data, explicit
hypotheses, every trial counted, costs included, and conclusions stated with
the uncertainty they actually have.

Write analysis code following `data-analysis` (polars, plotly, marimo,
verification depth) and `beautiful-python`. Backtest engine design, fill
models and live trading belong to `trading-systems`.

## Principles

1. **Hypothesis first.** State the economic reason a signal should work (who
   is on the other side, why the edge persists) *before* testing. A signal
   without a mechanism needs much stronger statistical evidence.
2. **Point-in-time everything.** At decision time *t* use only data that was
   *available* at *t* — including publication lags, indexer lags, restated
   fundamentals, delisted assets and the universe as it was then.
3. **Count every trial.** Log every variant tested (parameters, universes,
   horizons). The number of trials is an input to significance — see
   `references/validation.md`.
4. **Evaluate the signal before the strategy.** IC, decay, turnover and
   quantile spreads tell you whether there is information; a backtest tells
   you whether it survives costs and constraints. Do both, in that order.
5. **Costs and capacity are part of the result.** A gross Sharpe is a
   hypothesis, not a finding. Report net of fees, spread, impact and
   funding/borrow, with turnover and capacity.
6. **Out-of-sample is sacred.** Reserve a final holdout (by time) and touch
   it once. Everything before that is in-sample, including "validation".
7. **Prefer robust over optimal.** A signal that works across nearby
   parameters, sub-periods, sub-universes and venues beats a sharper peak.
8. **Report uncertainty and kill ideas cheaply.** Most ideas fail; say so
   clearly and early. A clear "no edge after costs" is a good outcome.

## Data access

Use the user's own market data tools. Before writing any loading code, look
for them in the project (a data package, loaders, a catalog of Parquet
datasets, a client library) and use their APIs and schemas. If you can't
find them, ask — don't silently substitute public APIs (ccxt, yfinance,
exchange REST) for the user's data. Record which datasets and snapshot
versions a study used.

## Research workflow

1. **Frame**: hypothesis, mechanism, universe, horizon, and what result
   would falsify it. Write it at the top of the notebook or script.
2. **Data audit** (point-in-time): coverage, gaps, survivorship (are dead
   assets present?), timestamp semantics (event time vs available time),
   outliers and bad prints. Market-specific checklists:
   `references/crypto-markets.md`, `references/onchain-defi.md`,
   `references/equities.md`.
3. **Construct the signal** as a pure function of point-in-time inputs;
   cross-sectionally normalize (rank / z-score, winsorize) and neutralize
   unintended exposures (`references/signal-research.md`).
4. **Measure information**: forward returns at several horizons, rank-IC
   time series, ICIR and t-stat (overlap-adjusted), IC decay, quantile
   portfolio returns and monotonicity, turnover and autocorrelation.
5. **Simulate a tradable portfolio** with realistic costs, funding/borrow,
   constraints and execution timing; intraday specifics in
   `references/intraday.md`. For full event-driven backtests use
   `trading-systems/references/backtesting.md`.
6. **Validate**: trial-adjusted significance (deflated Sharpe), parameter
   stability, sub-period and sub-universe robustness, purged walk-forward,
   then the one-time holdout (`references/validation.md`).
7. **Decide and document**: verdict (reject / needs more data / promising /
   ready for paper trading), evidence, caveats, number of trials, and next
   steps. Append the study to the research log.

Scale this to the request: "quick look at whether X predicts Y" can stop
after step 4 with an honest summary; "is this ready to trade" needs all
seven.

## Bundled statistics

`scripts/quant_stats.py` (polars + numpy + scipy) implements the
calculations that are easy to get subtly wrong. Import it or copy the
functions you need rather than re-deriving them:

- `forward_returns(df, horizons, ...)` — per-asset forward returns, labels only
- `rank_ic(df, signal, target, ...)` — per-period Spearman IC with counts
- `ic_summary(ic, overlap=h)` — mean IC, ICIR, hit rate, Newey–West t-stat
- `quantile_returns(df, signal, target, q=5)` — per-period quantile means
- `newey_west_tstat(x, lags)` — t-stat robust to autocorrelation / overlap
- `deflated_sharpe_ratio(returns, n_trials, var_trial_sharpes)` — Bailey &
  López de Prado probability that the Sharpe beats the best-of-N-trials null
- `probability_of_backtest_overfitting(trial_returns, n_splits)` — CSCV PBO
- `annualization_factor(freq, market)` — 365-day crypto vs 252-day equities

Run `uv run scripts/quant_stats.py` to execute its self-test.

## Research log

Keep an append-only log (JSONL or Parquet) with one record per study and
per variant tried: date, hypothesis, data snapshot, universe, horizon,
parameters, metrics (IC, ICIR, net Sharpe, turnover), and verdict. The log
supplies `n_trials` for deflated Sharpe and stops the same dead idea being
re-tested months later.

## Reporting

Lead with the verdict and the evidence that matters: net-of-cost
performance, IC and its t-stat, number of trials, robustness checks, and the
biggest risks (crowding, capacity, regime dependence, data issues). Show the
cumulative IC / PnL chart and quantile bar chart. Never present an
in-sample, gross, single-best-variant number as the result.

## Reference files

- `references/signal-research.md` — forward returns, normalization, neutralization, IC / ICIR, decay, quantile portfolios, turnover, combining signals, capacity
- `references/validation.md` — multiple testing, deflated Sharpe, PBO / CSCV, purged & embargoed CV, walk-forward, robustness checks, holdout discipline
- `references/crypto-markets.md` — universes with delistings, exchange data quality, perps: funding, basis, mark/index price, OI, liquidations; fees; 24/7 conventions
- `references/onchain-defi.md` — block vs available time, finality, supply and unlocks, DEX data, MEV and wash trading, address labels, indexer lag
- `references/equities.md` — point-in-time fundamentals, corporate actions, delisting returns, universes, sector neutralization, borrow, earnings timing
- `references/intraday.md` — bar types, microstructure noise, intraday seasonality, execution assumptions, cost models, overlapping returns

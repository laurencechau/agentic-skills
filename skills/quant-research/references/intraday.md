# Intraday research (minutes to hours)

At intraday horizons, costs and execution assumptions are usually larger
than the signal. Model them first.

## Bars

- **Time bars** are simple and align across assets; **volume / dollar
  bars** sample more evenly in information and reduce heteroskedasticity —
  but they don't align across assets, which complicates cross-sectional
  work.
- Build bars from trades with clear rules: timestamp = bar close (or open,
  stated), OHLC from trades ordered by exchange time, VWAP, trade count,
  buy/sell volume if aggressor side is known.
- Mark bars with no trades and bars affected by collection gaps; don't
  forward-fill prices into zero-return bars silently.

## Microstructure noise

- **Bid–ask bounce**: last-trade prices alternate between bid and ask,
  creating fake short-term reversal. Use mid prices (from quotes) for
  short-horizon returns where possible.
- Stale prices in illiquid assets create spurious lead–lag relationships.
- Realized volatility from very fine sampling is biased upward by noise;
  use 5-minute sampling or noise-robust estimators.

## Seasonality

- Strong intraday patterns in volume, volatility and spreads: session
  opens/closes (US equities open/close; for crypto the US equity open,
  Asia/EU sessions), funding timestamps for perps, scheduled macro
  releases.
- Normalize features by time-of-day (e.g. volume relative to the same
  time-of-day average) before comparing across the day.

## Execution assumptions

- The signal at bar *t*'s close can trade no earlier than the next bar;
  add realistic latency for your infrastructure.
- Fill price: next bar's open, VWAP, or mid ± half-spread + impact — never
  the close the signal saw.
- Limit-order strategies: assume fills only when price trades through,
  include adverse selection (fills are more likely just before prices move
  against you), and partial fills.
- Respect order rate limits and minimum sizes.

## Cost models

- Cost per trade ≈ half-spread + fees + impact; impact ≈ k · σ · √(Q / V)
  (square-root law) with σ the volatility and Q/V the participation over
  the trading horizon. Calibrate k from the user's own fills when
  available.
- Report break-even cost: the cost per trade at which net returns reach
  zero. If it's below a realistic taker cost, the idea is not tradable as
  a taker strategy.

## Statistics at high frequency

- Many observations ≠ many independent observations: returns are
  autocorrelated and overlapping horizons share data. Use Newey–West
  standard errors (`quant_stats.newey_west_tstat`) or block bootstrap.
- Aggregate to daily PnL for Sharpe and drawdown reporting; intraday
  Sharpe annualized from per-bar data overstates significance when bars
  are dependent.
- Regime changes (exchange fee changes, new market makers, venue
  migrations) can end intraday edges abruptly — check stability over time.

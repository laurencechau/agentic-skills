# Equities

## Point-in-time fundamentals

- Fundamentals are indexed by **fiscal period end** but known only at the
  **filing / announcement date** (often 30–90 days later). Join on the
  availability date (`join_asof` on announcement time + a lag), never on
  period end.
- Use **as-first-reported** values, not later restatements; most standard
  databases overwrite history unless you use their point-in-time product.
- Earnings announcements happen before the open or after the close —
  attach them to the first tradable session after the release.
- Analyst estimates: use the estimate as of the date, not the final
  consensus.

## Prices, corporate actions and returns

- Use **total returns** (price + dividends) and split-adjusted prices for
  signals; raw prices for share-count-based values (market cap) at the
  date.
- Adjusted price histories are back-adjusted as of *today* — fine for
  returns, wrong for price-level filters (e.g. "price > $5" must use the
  unadjusted price at the time).
- Mergers, spin-offs and ticker changes need a permanent security ID
  (e.g. a vendor's permanent ID), not tickers, which are reused.

## Survivorship and delisting

- Include delisted stocks and their **delisting returns** (often strongly
  negative for performance-related delistings). Dropping them inflates
  small-cap and value/reversal strategies.
- Index membership must be historical (as-of constituents), not today's
  list.

## Universe

- Point-in-time liquidity filters (trailing median dollar volume),
  minimum price (unadjusted), exchange, share class, excluding ADRs,
  ETFs, SPACs, REITs or financials if the signal isn't meant for them.
- Small and micro caps: many anomalies live there; check if they survive
  in liquid, borrowable names.

## Neutralization and risk

- Sector/industry neutralize (GICS or similar, as of date), and control
  for size, beta, value, momentum and volatility exposures.
- Compare against standard factor returns (e.g. Fama–French / momentum)
  to measure alpha vs factor exposure.

## Costs and constraints

- Spread and impact grow quickly for small caps; model costs by
  liquidity bucket.
- Short side: borrow availability and fees vary; hard-to-borrow names
  have high fees or can't be shorted; include short rebates/fees.
- Market hours: signals using closing data trade the next open at the
  earliest (or close-to-close with a delay); overnight and intraday
  returns behave differently — test both.

## Calendars

- Trading calendars (holidays, half days) per exchange; 252 trading days
  per year for annualization.
- Daylight saving shifts between US and European sessions matter for
  cross-market intraday signals.

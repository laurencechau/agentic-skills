# Crypto markets (spot and perpetuals)

## Contents

1. Universe construction and survivorship
2. Exchange data quality
3. Time and calendar conventions
4. Perpetual futures: funding, mark/index, basis
5. Open interest, liquidations and positioning data
6. Costs, shorting and capacity
7. Common crypto signal families and their traps

---

## 1. Universe construction and survivorship

- Include **delisted** and **dead** tokens with their full history up to
  delisting; a universe of "coins listed today" is survivorship-biased
  (crypto has a very high death rate).
- Define the universe **as of each date**: listed on the venue, minimum
  history (e.g. 30–60 days since listing to avoid launch volatility),
  minimum liquidity (rolling median dollar volume), excluding stablecoins,
  wrapped/staked duplicates (WBTC, stETH), leveraged tokens and pegged
  assets unless intended.
- Symbol changes, redenominations (1000x contracts like `1000PEPE`), token
  migrations and ticker reuse must be mapped to a stable asset ID; check
  for price jumps by factors of 10/1000 at mapping boundaries.
- Quote currency: USDT vs USDC vs USD pairs differ; stablecoin depegs
  (USDC March 2023, UST May 2022) contaminate returns quoted in them.

## 2. Exchange data quality

- Reported volume on many venues is inflated by wash trading; prefer
  volume from reputable venues, or proxies (order-book depth, spread,
  trade-size distribution) for liquidity filters.
- Prices differ across venues; pick a primary venue per asset or a
  volume-weighted composite, and don't mix venues within a time series.
- Gaps and outages (exchange downtime, API gaps) → missing bars; detect
  and mark them rather than forward-filling into fake zero returns.
- Bad prints / flash crashes: wicks on a single venue; filter with
  cross-venue checks or robust bar construction before computing signals.
- Timestamps: confirm whether a bar's timestamp is its open or close, and
  whether it's exchange time; keep everything UTC.
- When using the user's collected data, verify collection gaps (collector
  downtime) separately from market gaps.

## 3. Time and calendar conventions

- Markets trade 24/7: annualize daily stats with 365 (√365 for vol and
  Sharpe), hourly with 24 × 365.
- Weekend and Asia/EU/US session effects exist; daily bars should use a
  fixed UTC cutoff (00:00 UTC is standard) — document it.
- Funding times (often every 8h at 00:00/08:00/16:00 UTC, but some venues
  and contracts use 1h or 4h) create intraday seasonality in perps.

## 4. Perpetual futures: funding, mark/index, basis

- **Funding**: periodic payment between longs and shorts proportional to
  position notional; positive rate → longs pay shorts. Include it in
  forward returns for any position held over a funding timestamp.
  Funding rates are known (or predictable) shortly before payment —
  respect when the *final* rate is published for point-in-time use.
- **Mark price** (used for liquidations and unrealized PnL) vs **last
  price** vs **index price** (spot composite). Use mark/index for PnL
  marks, last/trade prices for executable fills.
- **Basis** = perp (or dated future) price / spot − 1; annualize for carry
  comparisons. Funding and basis are related but not identical.
- Carry strategies (long spot / short perp when funding is positive)
  depend on: funding persistence, borrow/margin costs, exchange
  counterparty risk, and liquidation risk on the short leg in squeezes.
- Contract specs differ (linear USDT-margined vs inverse coin-margined);
  inverse contracts have non-linear PnL in USD.

## 5. Open interest, liquidations and positioning data

- OI, long/short ratios, liquidation feeds and funding are popular
  signals; check publication timing and revisions per venue, and whether
  aggregated data from a vendor is available in real time or backfilled.
- Liquidation data is often sampled or capped by venues (e.g. only largest
  per second) — treat counts as lower bounds.

## 6. Costs, shorting and capacity

- Fees: maker/taker by tier (taker is the honest default for backtests),
  plus spread and impact; funding for perps; borrow for spot shorts.
- Shorting small caps is often only possible through perps, which exist
  for a subset of assets and appear later than spot listings — the
  shortable universe is smaller and changes over time.
- Capacity: thin order books outside the top ~50 assets; size limits per
  venue; use depth or dollar volume to cap positions.
- Counterparty/venue risk (FTX 2022) is a real tail risk for carry and
  market-neutral books.

## 7. Common crypto signal families and their traps

| Family | Typical construction | Trap |
|---|---|---|
| Momentum / trend | 7–90d returns, vol-scaled | Dominated by BTC beta and market regime; neutralize vs BTC/market |
| Short-term reversal | 1–3d returns | Huge turnover; bid-ask bounce inflates it on illiquid names |
| Funding / carry | funding rate level or trend | Squeeze risk; funding published timing; ignores borrow on spot leg |
| Basis / term structure | perp or futures premium | Venue-specific; inverse vs linear contracts |
| Volume / attention | volume shocks, social data | Wash-trading volume; social data revisions/backfill |
| Listing / delisting events | new listings on major venues | Event dates known only after announcement; announcement vs listing time |
| On-chain flows | exchange inflows, whale moves | Label quality and look-ahead in labels — see `onchain-defi.md` |
| Size / liquidity | market cap, volume | Circulating supply data quality; survivorship |

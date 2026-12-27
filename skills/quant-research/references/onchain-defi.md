# On-chain and DeFi data

On-chain data looks complete and objective, but it's full of point-in-time
traps: it is indexed after the fact, labels are assigned later, and supply
numbers depend on definitions.

## Time: block time vs available time

- Each record has a **block timestamp**, but your system could only know it
  after the block was produced, propagated, **finalized** (or sufficiently
  confirmed) and **indexed**. Use available time = max(block time +
  confirmation delay, indexer ingestion time) for signals.
- Indexers and vendors backfill and re-process; historical datasets may
  contain data that was not available in real time (missed blocks, later
  decoded events). Prefer data you collected live, or vendor point-in-time
  snapshots, for signal research.
- Reorgs: on chains with probabilistic finality, recent blocks can be
  replaced; treat unconfirmed data as provisional.
- Chain clocks differ (block times from ~0.4s to 12s+); align to UTC bars
  by available time.

## Supply, unlocks and token economics

- Market cap depends on **circulating** supply, which is a definition, not
  a fact; sources disagree. Fully diluted valuation uses total/max supply.
- Token **unlock / vesting schedules** are known in advance (often from
  docs or vesting contracts) and are legitimate point-in-time signals —
  but only from the date the schedule was public, and schedules change.
- Airdrops, burns, rebases and staking derivatives change balances without
  trades; adjust supply-based metrics accordingly.

## DEX and DeFi data

- Prices from AMM pools depend on pool liquidity; thin pools produce
  extreme prints. Use liquidity-weighted prices across pools, minimum
  liquidity filters, and TWAPs rather than single swaps.
- Volume includes wash trading, MEV bots (sandwiches, arbitrage) and
  self-trades; filter by known bot addresses or trade patterns where
  possible.
- Pool TVL changes with token prices — separate price effects from real
  deposits/withdrawals.
- Lending protocol metrics (utilization, borrow rates) and liquidation
  thresholds are useful stress signals; read them as of the block.
- Smart contract events need correct decoding per contract version;
  proxies and upgrades change ABIs over time.

## Address labels and "smart money"

- Labels (exchange wallets, funds, "smart money", whales) are assigned
  **after the fact**, often *because* an address later turned out to be
  profitable or important. Using today's labels on historical data is
  look-ahead bias. Use labels only from the time they existed, or define
  cohorts from information available at the time (e.g. trailing PnL as of
  *t*).
- Exchange wallet sets are incomplete and change; exchange inflow/outflow
  metrics have coverage gaps and reclassifications.
- One entity controls many addresses; flows between its own addresses are
  not market activity.

## Cross-chain and bridges

- The same asset exists natively and bridged on several chains (USDC vs
  USDC.e); de-duplicate before aggregating supply or flows.
- Bridge flows are delayed and can fail; bridge hacks are tail events.

## Practical checklist

- [ ] Every on-chain feature has an available-time column, and the signal
      uses it
- [ ] Labels and cohorts are point-in-time
- [ ] Supply definition stated (circulating source, FDV)
- [ ] DEX prices liquidity-filtered; wash/MEV volume handled
- [ ] Chain/indexer gaps detected and marked
- [ ] Results checked on more than one chain or protocol where applicable

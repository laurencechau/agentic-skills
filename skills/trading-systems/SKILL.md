---
name: trading-systems
description: How to build reliable trading software in Python — market data collectors, websocket/REST exchange and broker integrations, order management, pre-trade risk checks, position tracking, backtesting engines, and live trading/price dashboards. Use this skill whenever the code touches prices, quantities, orders, fills, positions, exchanges, brokers, tickers/symbols, OHLCV bars, order books, strategies, or backtests — crypto, equities, FX or futures — even if the user only says "bot", "feed", "strategy" or "collector". Use it together with the beautiful-python skill for general code style.
---

# Trading systems

Trading code fails differently from other software: the dangerous bugs don't
crash. A float price that rounds wrong, a retried order that fills twice, a
feed that silently stops, a backtest that peeks one bar into the future —
each looks fine until it costs money. This skill is about making those
failure modes impossible or loud.

Write the code itself following the `beautiful-python` skill (typing,
dataclasses, asyncio structure, testing, tooling). This skill adds the
domain rules on top.

## Principles

1. **Exact numbers for money.** Prices, quantities, fees, balances and P&L
   are `Decimal` (built from strings) or integer ticks/lots — end to end,
   including storage and APIs. Floats are for analytics only.
2. **Instrument rules are data.** Tick size, lot size, min quantity, min
   notional and price bands come from the venue's instrument metadata and
   live in a typed `Instrument` object; every order is rounded and validated
   against it before it leaves the process.
3. **Every order is idempotent and traceable.** Generate a client order ID
   (`uuid.uuid7()`) before sending, persist it, and use it to reconcile.
   A timeout means "unknown", not "failed" — never blindly resend.
4. **Risk checks are mandatory and independent.** Pure, unit-tested
   functions (max order size, max notional, max position, price bands,
   kill switch) run between strategy and execution, and can't be bypassed
   by strategy code.
5. **Assume the feed will lie and stall.** Reconnect with backoff, detect
   staleness, resubscribe and resync after reconnects, check sequence
   gaps, and record both exchange time and receive time.
6. **Time is UTC and explicit.** Aware UTC timestamps, epoch-int storage,
   monotonic clocks for timeouts, exchange calendars for sessions.
7. **Separate strategy, risk, execution and I/O.** Strategies are pure
   decision logic over events; they never call the exchange directly. That
   makes them testable and lets the same code run in backtest, paper and
   live.
8. **Fail safe and loud.** Unknown state → stop trading and alert, don't
   guess. Paper vs live is explicit config, and live requires opt-in.

## Typical architecture

```
feeds ──► normalizer ──► (bounded queue) ──► strategy ──► risk ──► execution ──► venue
  │                                             ▲                    │
  └──► recorder (Parquet/DB)        positions ◄─┴──── fills/acks ◄───┘
```

Each box is a component in one `asyncio.TaskGroup` with a clear typed
interface (`Trade`, `Quote`, `Bar`, `OrderRequest`, `Fill`). The venue
adapter is a `Protocol`, so tests and backtests swap in a simulated venue.

## Workflow

1. Identify which parts the task touches, and read the matching reference
   (below) before writing code.
2. Model the domain types first: `Instrument`, `Side` (Enum), `Order`,
   `OrderStatus` (Enum state machine), `Fill`, `Position`, `Trade`/`Bar`.
3. Write the pure core (rounding, risk, bar aggregation, strategy
   decisions) with exhaustive unit tests, including edge cases: zero/
   negative values, rounding boundaries, exactly-at-limit, out-of-order and
   duplicate messages.
4. Wrap I/O around it (feeds, venue adapters, storage) with fakes in tests.
5. State the remaining risks plainly in your reply (e.g. "fills are not
   reconciled after restart"). Users of trading code need to know what
   isn't handled.

Don't invent exchange API details. If the venue, message format or
subscribe protocol isn't given, make it a clearly marked, easily changed
adapter and say so.

## Reference files

- `references/prices-and-time.md` — Decimal vs ticks, instrument rules, rounding direction, exchange vs receive time, calendars
- `references/market-data.md` — websocket feeds, reconnect/resync, sequence gaps, order books, bar aggregation, late data, recording to Parquet
- `references/orders-and-risk.md` — order lifecycle state machine, client order IDs, timeouts and reconciliation, pre-trade risk checks, positions, kill switch
- `references/backtesting.md` — look-ahead and survivorship bias, fill/fee/slippage models, sharing code with live trading, walk-forward evaluation, metrics
- `references/operations.md` — paper vs live config, API keys, audit trail, monitoring/alerts, restarts and recovery
- `references/dashboards.md` — live price/position dashboard backends: snapshots + updates, conflation per client, staleness, exact values over JSON

For researching whether a signal or strategy has an edge (IC, factor
analysis, overfitting checks), use the `quant-research` skill; for general
analysis and notebooks over market data, the `data-analysis` skill.

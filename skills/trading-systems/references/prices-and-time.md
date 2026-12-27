# Prices, quantities, and time

## Representation

| Value | Representation |
|---|---|
| Order prices, quantities, fees, balances, P&L | `Decimal` from `str`, or integer ticks/lots |
| Hot-path internal state (order books, matching) | integer ticks/lots |
| Storage | Parquet `decimal128(p, s)`, or int64 ticks + instrument scale; DB `NUMERIC` |
| JSON over the wire | strings (`"64250.50"`), never JS numbers |
| Analytics (returns, volatility, indicators) | `float64` columns — convert explicitly |

- `Decimal("64250.5")`, never `Decimal(64250.5)`.
- Parse feeds with `json.loads(raw, parse_float=Decimal)` or read string
  fields directly into `Decimal`.
- Never mix floats into Decimal arithmetic; `Decimal * float` raises
  `TypeError` — good — but `Decimal(str(x))` on a computed float hides the
  error. Convert at the boundary, once.

## Instrument rules

```python
@dataclass(frozen=True, slots=True)
class Instrument:
    symbol: str
    tick_size: Decimal       # price increment
    lot_size: Decimal        # quantity increment
    min_qty: Decimal
    min_notional: Decimal
```

Load these from the venue's metadata endpoint at startup and refresh
periodically — they change. Never hardcode them.

## Rounding

```python
from decimal import ROUND_CEILING, ROUND_DOWN, ROUND_FLOOR

def round_qty(qty: Decimal, inst: Instrument) -> Decimal:
    return (qty / inst.lot_size).to_integral_value(ROUND_DOWN) * inst.lot_size

def round_limit_price(price: Decimal, side: Side, inst: Instrument) -> Decimal:
    # Never make the limit more aggressive than requested.
    mode = ROUND_FLOOR if side is Side.BUY else ROUND_CEILING
    return (price / inst.tick_size).to_integral_value(mode) * inst.tick_size
```

- Quantity always rounds **down** — never trade more than intended.
- Limit prices round **away from aggressive**: buys down, sells up.
- After rounding, re-validate: quantity ≥ `min_qty`, notional ≥
  `min_notional`, price > 0. Rounding can turn a valid order invalid.
- Check risk limits on the **rounded** values — that's what gets sent.
- Display rounding (`f"{price:,.2f}"`) is separate from order rounding.

## Time

- Every market event carries **exchange time** (from the message) and
  **receive time** (`time.time_ns()` on arrival). The difference is feed
  latency; growing latency is an early warning.
- Store timestamps as int64 epoch ns/ms or aware UTC; convert with
  `datetime.fromtimestamp(ms / 1000, UTC)` only for display.
- Bars align to the **exchange timestamp**, in UTC, not arrival time.
- Timeouts, heartbeats, rate limits: `time.monotonic()`.
- Sessions, holidays, half-days, DST: an exchange calendar
  (`exchange_calendars`, the venue API) with `zoneinfo` — never hardcoded
  `9:30–16:00`. Crypto trades 24/7 but still has maintenance windows.
- Keep hosts NTP-synced; log clock skew between exchange and local time.

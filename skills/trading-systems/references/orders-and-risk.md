# Orders, risk, and positions

## Contents

1. Order model and lifecycle
2. Submitting orders safely
3. Pre-trade risk checks
4. Positions and P&L
5. Kill switch and cancel-on-disconnect
6. Testing

---

## 1. Order model and lifecycle

```python
class Side(StrEnum):
    BUY = auto()
    SELL = auto()

class OrderStatus(StrEnum):
    PENDING_NEW = auto()       # created locally, not yet acknowledged
    NEW = auto()               # acknowledged by venue
    PARTIALLY_FILLED = auto()
    FILLED = auto()
    PENDING_CANCEL = auto()
    CANCELLED = auto()
    REJECTED = auto()
    UNKNOWN = auto()           # sent, no response — must be reconciled

@dataclass(frozen=True, slots=True)
class OrderRequest:
    client_order_id: str
    symbol: str
    side: Side
    qty: Decimal
    limit_price: Decimal
```

- Status transitions go through one function with an allowed-transition
  table (see `beautiful-python`'s `classes.md`); illegal transitions raise
  and alert.
- Terminal states: `FILLED`, `CANCELLED`, `REJECTED`. Venue messages can
  arrive out of order (fill before ack) — the state machine must accept
  that.
- Track `filled_qty` and `avg_fill_price` from fills, not from status
  messages.

## 2. Submitting orders safely

```python
async def submit(self, req: OrderRequest) -> OrderAck:
    self._store.record_pending(req)              # persist BEFORE sending
    try:
        async with asyncio.timeout(self._timeout):
            return await self._venue.place_order(req)
    except TimeoutError:
        self._store.mark_unknown(req.client_order_id)
        log.warning("order %s timed out; reconciling", req.client_order_id)
        raise                                    # no blind retry
```

- `client_order_id` (`uuid.uuid7()`, or the venue's format) is generated
  once per *intent* and reused on any resubmission — venues deduplicate on
  it.
- **Timeout = unknown.** The order may be live. Reconcile by querying the
  venue by client order ID (or open orders) before doing anything else for
  that symbol. Retrying a timed-out order with a new ID can double the
  position.
- Classify venue errors: **rejections** (insufficient funds, invalid
  price — don't retry), **transient** (rate limit, 5xx — retry same ID with
  backoff), **unknown** (timeouts, dropped connections — reconcile).
- Respect order rate limits client-side (token bucket on
  `time.monotonic()`).
- On startup, reconcile open orders and positions with the venue before
  trading; never trust local state alone after a restart.

## 3. Pre-trade risk checks

Pure functions over (order, instrument, current positions, limits), run
after rounding and before submission, returning or raising a specific
rejection:

- quantity > 0, ≥ min qty, aligned to lot size
- notional (`qty × price`) ≤ max per order, ≥ venue minimum
- resulting position ≤ max position per symbol / total gross exposure
- limit price within a band around the reference price (fat-finger check)
- open order count and order rate within limits
- kill switch not engaged; instrument tradable (session open, not halted)

```python
def check_order(req: OrderRequest, ctx: RiskContext) -> None:
    notional = req.qty * req.limit_price
    if notional > ctx.limits.max_order_notional:
        raise RiskRejected(f"{req.symbol}: notional {notional} > {ctx.limits.max_order_notional}")
    ...
```

Risk limits are config, loaded and validated at startup; the risk layer
sits between strategy and execution so no strategy can bypass it. Log every
rejection with the values involved.

## 4. Positions and P&L

- Positions are derived from **fills** (with fill IDs to deduplicate),
  periodically reconciled against the venue's reported balances/positions;
  alert on mismatch.
- Realized P&L per fill using a defined cost basis (average cost or FIFO —
  document which); unrealized P&L from mark price; fees tracked separately
  and in their own currency.
- All in `Decimal`; aggregate across currencies only with explicit FX
  conversion.

## 5. Kill switch and cancel-on-disconnect

- A kill switch (config flag, signal, or endpoint) that blocks new orders
  and cancels open ones; risk checks consult it on every order.
- Use the venue's cancel-on-disconnect / dead-man's-switch if available.
- Automatic triggers: max daily loss, too many rejects, position
  mismatch, stale market data while orders are open.
- Decide explicitly what shutdown does with open orders (cancel or leave),
  and log it.

## 6. Testing

- Unit-test rounding and risk at boundaries: exactly at limit, one tick
  over, values that become invalid after rounding, zero and negative
  inputs, `Decimal("NaN")`.
- Assert the venue is **not called** when risk rejects.
- Test the state machine with out-of-order messages (fill before ack,
  duplicate fills).
- Test timeout handling: order marked UNKNOWN, no resubmission with a new ID.
- Use a fake venue implementing the same Protocol; no network in unit tests.

# Market data

General asyncio structure (TaskGroup, timeouts, cancellation, bounded
queues, graceful shutdown) follows `beautiful-python`'s `concurrency.md`.
This file covers what is specific to market feeds.

## Contents

1. Feed connection lifecycle
2. Normalizing messages
3. Sequence numbers, snapshots and order books
4. Backpressure and conflation
5. Bar aggregation and late data
6. Recording
7. Monitoring

---

## 1. Feed connection lifecycle

```python
async def run_feed(venue: VenueFeed, symbols: Sequence[str], out: asyncio.Queue[MarketEvent]) -> None:
    backoff = Backoff(initial=0.5, maximum=30.0)
    while True:
        try:
            async with venue.connect() as conn:
                await conn.subscribe(symbols)
                backoff.reset()
                while True:
                    async with asyncio.timeout(STALE_AFTER):
                        raw = await conn.recv()
                    for event in venue.normalize(raw, received_ns=time.time_ns()):
                        await out.put(event)
        except (ConnectionClosed, OSError, TimeoutError) as exc:
            delay = backoff.next()                    # exponential + jitter
            log.warning("feed down: %s; reconnecting in %.1fs", exc, delay)
            await asyncio.sleep(delay)
```

- **Staleness**: no message for N seconds (tuned per venue/symbol
  activity; use pings/heartbeats where the venue offers them) means
  reconnect.
- **Resubscribe on every reconnect**; many venues also require periodic
  re-auth or reconnect (e.g. 24h connection limits).
- **Expected errors** (disconnects, timeouts) are retried; **unexpected**
  ones (parse bugs, storage full) propagate and crash loudly under a
  supervisor (systemd/Docker `restart: always`).
- Respect connection and subscription rate limits; batch subscriptions.
- Keep the venue protocol in an adapter (`VenueFeed` Protocol). If the
  subscribe format isn't known, isolate it in one clearly named function and
  say so.

## 2. Normalizing messages

Convert every venue message into your own typed events at the edge:

```python
@dataclass(frozen=True, slots=True)
class Trade:
    symbol: str
    price: Decimal
    size: Decimal
    side: Side | None
    exchange_ns: int
    received_ns: int
    trade_id: str | None
```

Use `match` on message type; log and count malformed messages (rate-limited)
instead of crashing or silently dropping. Deduplicate by `trade_id` where
the venue provides one — replays after reconnects are common.

## 3. Sequence numbers, snapshots and order books

- If messages carry sequence numbers, track the last one per channel; on a
  gap, treat local state as invalid and resync.
- Order books: subscribe to deltas, buffer them, fetch a snapshot, discard
  buffered deltas older than the snapshot's sequence, apply the rest, then
  apply live deltas. Any gap → rebuild from a new snapshot.
- Keep book levels in integer ticks or Decimal; a `dict[price, size]` per
  side plus a sorted view (`sortedcontainers.SortedDict`, or sort on read
  for small books). Size 0 means remove the level.
- Validate periodically: best bid < best ask; checksum if the venue
  provides one.

## 4. Backpressure and conflation

- Bounded queues between components (`asyncio.Queue(maxsize=...)`).
- Choose per consumer: **lossless** (recorders: block or spill to disk,
  and alert) vs **conflated** (UIs, some strategies: keep only the latest
  quote per symbol).
- Measure queue depth; a growing queue means the consumer can't keep up.

## 5. Bar aggregation and late data

- Bucket by exchange time:
  `start_ns = exchange_ns - exchange_ns % 60_000_000_000`.
- OHLC from trades ordered by exchange time (not arrival), volume as
  `Decimal` sum, plus trade count (and VWAP if useful).
- Close a bar when the local clock passes `bar_end + grace` (a
  watermark, e.g. 2–5 s); trades arriving after that are counted and logged
  as late — not written as a second, conflicting bar.
- Decide and document: emit empty bars for minutes without trades or not;
  mark bars incomplete when the collector was disconnected for part of the
  minute.
- Bar aggregation is a pure class — test it with handcrafted trades,
  including out-of-order and late ones.

## 6. Recording

- Parquet with explicit schema (`decimal128` or int ticks, timestamps as
  `timestamp[ns, UTC]`), zstd compression, partitioned by date (and symbol
  for large sets): `data/bars/date=2026-10-31/…`.
- Write in batches (by size or time), off the event loop
  (`asyncio.to_thread`), atomically (temp file + rename).
- Many small files are fine short-term; compact per day with a separate job.
- Flush buffered data on shutdown; on restart, expect possible duplicates
  for the last interval and make readers deduplicate by key.
- Raw message capture (compressed JSONL) alongside normalized data makes
  bugs reproducible and allows re-normalization later.

## 7. Monitoring

Track per feed/symbol: last message time, messages/sec, reconnect count,
gap/resync count, late/malformed count, exchange→receive latency, queue
depth. Alert on staleness during trading hours, not on every reconnect.

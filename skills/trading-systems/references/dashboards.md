# Live dashboards (backend)

Backends that show prices, positions, orders and P&L to browsers in real
time. Charts and analysis notebooks are covered by the `data-analysis`
skill.

## Shape of the backend

- One in-process **state store** (latest quote per symbol, positions,
  open orders) updated by feed/venue consumers; HTTP endpoints read
  snapshots from it.
- FastAPI (or Starlette) with a `lifespan` context manager that starts
  consumers in a `TaskGroup` and cancels them on shutdown — not
  `@app.on_event`.
- The store is the only shared state; consumers write, handlers read.

## WebSocket push

- On connect: send a **snapshot**, then **updates**. Include a sequence
  number or timestamp so the client can detect gaps and request a fresh
  snapshot.
- **Per-client conflation**: each connection has a small buffer holding
  only the latest update per key (symbol). A slow browser gets fewer,
  fresher updates; it can never block the feed or other clients, and
  memory is bounded by the number of symbols.
- Batch updates (e.g. flush every 100–250 ms) instead of one message per
  tick.
- Watch for client disconnects (receive loop) so subscriptions are
  released promptly; send with a timeout and drop clients that stay stuck.
- Let clients subscribe to a subset of symbols.

## Data on the wire

- Prices and quantities as **strings** (`"64250.50"`) — JS numbers are
  float64.
- Timestamps as epoch ms ints or ISO 8601 UTC; include both exchange time
  and server receive time when latency matters.

## Freshness and health

- Show staleness explicitly: each value carries its age; the UI greys out
  stale symbols.
- `/health` reports readiness: feeds connected and data fresh (503
  otherwise), separate from process liveness.

## Security

Dashboards often expose positions and P&L: require authentication, use
read-only venue keys, never send API keys or account identifiers to the
browser, and don't expose order-entry endpoints from a monitoring
dashboard without explicit design for it.

## Testing

Test the store and conflation logic as pure units; test endpoints with
`httpx.AsyncClient` (ASGI transport) or a real uvicorn server on a random
port for WebSockets; drive feeds with fakes.

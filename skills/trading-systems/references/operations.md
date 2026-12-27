# Operations: config, keys, audit, monitoring

General service practices (typed config, secrets handling, structured
logging, safe I/O) follow `beautiful-python`'s
`services-and-security.md`. This file covers what's specific to running
trading software.

## Environments

- An explicit `mode: Literal["backtest", "paper", "live"]` (or Enum) in
  config — never inferred from which keys happen to be set.
- `live` requires an explicit opt-in (a flag or env var such as
  `TRADING_MODE=live`) and logs a prominent banner at startup with venue,
  account and risk limits.
- Separate API keys per environment; paper keys can't trade live.
- Validate risk limits at startup; refuse to start live without them.

## API keys

- Least privilege: trading keys without withdrawal permission; read-only
  keys for collectors and dashboards; IP allowlists where the venue
  supports them.
- Loaded from env/secret manager into a type that hides the value in
  `repr` and logs (`field(repr=False)` / `SecretStr`).
- Request signing (HMAC) through the venue's documented scheme; compare
  signatures with `hmac.compare_digest`. Never log signed payloads.

## Audit trail

- Every order intent, risk decision, submission, ack, reject, cancel and
  fill is appended to an audit log (DB table or append-only JSONL), with
  client order ID, venue order ID, timestamps (exchange + local), values
  as strings/Decimal, and the strategy/config version.
- Audit records are written before acting where possible (intent →
  submit → result), so a crash leaves a trace.

## Monitoring and alerts

Alert (not just log) on:
- market data stale during trading hours
- order rejects above a threshold, or any UNKNOWN order state
- position/balance mismatch vs the venue
- daily loss limit approached/hit; kill switch engaged
- process restarts, clock skew, rising feed latency

Expose metrics (Prometheus or similar): orders/sec, rejects, fills,
latency (decision→ack), positions, P&L, feed freshness.

## Restarts and recovery

- Run under a supervisor (systemd `Restart=always`, Docker restart
  policy) and crash on unexpected errors rather than continue in an
  unknown state.
- On startup: load config → connect → **reconcile** open orders,
  positions and balances with the venue → only then enable trading.
- Make startup reconciliation results visible in logs and alerts.
- Graceful shutdown: stop strategy → apply the configured open-order
  policy (cancel/leave) → flush audit and recorders → disconnect.

## Deployment hygiene

- Pin dependencies (`uv.lock`); deploy a tagged version; record the
  version in the audit log.
- Roll out new strategies in paper first, then live with reduced limits.
- Keep a runbook: how to engage the kill switch, flatten positions, and
  restart safely.

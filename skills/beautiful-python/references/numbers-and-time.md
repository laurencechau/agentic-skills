# Numbers and time

Numeric and time bugs rarely crash — they produce slightly wrong totals and
timestamps that are off by an hour. Choose representations deliberately.

## Exact vs approximate numbers

Binary floats cannot represent most decimal fractions exactly
(`0.1 + 0.2 != 0.3`).

- **Money and other exact decimal quantities**: `decimal.Decimal`, built
  from `str` (`Decimal("19.99")`, never `Decimal(19.99)`), or integers in
  minor units (`amount_cents: int`).
- Parse JSON straight to Decimal: `json.loads(raw, parse_float=Decimal)`.
- Round with an explicit mode at a defined point:
  `total.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)`.
- **Measurements, statistics, science**: `float` is right — compare with
  `math.isclose(a, b, rel_tol=..., abs_tol=...)`, never `==`.
- `fractions.Fraction` for exact rational arithmetic (rarely needed).
- `//` and `%` floor toward negative infinity (`-7 // 2 == -4`); use
  `math.trunc` or `divmod` deliberately when signs matter.
- `round()` uses banker's rounding (`round(2.5) == 2`); use `Decimal` with
  an explicit rounding mode when the rule matters.
- Underscores for readability: `1_000_000`.

## Time: aware, UTC, and the right clock

- **Wall-clock timestamps** are timezone-aware UTC: `datetime.now(UTC)`.
  Naive datetimes are bugs waiting for a DST change or a server in another
  zone.
- **Local time only at the edges** (display, user input, calendar rules):
  `ts.astimezone(ZoneInfo("Europe/Berlin"))`. Use `zoneinfo`, never fixed
  offsets.
- **Durations, timeouts, rate limits, latency**: `time.monotonic()`
  (`time.perf_counter()` for benchmarks). The wall clock can jump; monotonic
  clocks can't.
- **Epoch integers**: many APIs send epoch milliseconds/nanoseconds. Keep
  them as `int` in hot paths and storage; convert with
  `datetime.fromtimestamp(ms / 1000, UTC)` when needed (for exact ns use
  `divmod(ns, 1_000_000_000)` to avoid float rounding).
- **Text**: ISO 8601 (`ts.isoformat()`, `datetime.fromisoformat`).
- `date` for calendar days, `datetime` for instants, `timedelta` for
  durations — don't encode one as another.

## Identifiers

- `uuid.uuid7()` (3.14) for new IDs: unique and time-ordered, so they sort
  and index well. `uuid4()` when ordering must not leak creation time.
- `secrets.token_urlsafe()` for tokens — never `random`.

## Testing time-dependent code

Inject the clock (`Callable[[], datetime]` or a small `Clock` protocol)
instead of calling `datetime.now` deep inside logic, so tests can freeze and
advance time. Same for randomness: pass a `random.Random(seed)`.

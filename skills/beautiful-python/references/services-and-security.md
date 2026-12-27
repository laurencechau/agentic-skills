# Services: configuration, logging, secrets, and safety

For applications that run unattended: services, workers, bots, APIs.

## Configuration

- Load config once at startup into a typed, frozen object (dataclass, or
  `pydantic-settings` if already a dependency) from env vars and/or a TOML
  file (`tomllib`). Pass it down explicitly; don't read `os.environ` deep
  inside logic.
- Fail fast at startup on missing or invalid config, naming the variable.
- Make dangerous modes (production, destructive operations) require an
  explicit opt-in, never a default.

## Secrets

- Credentials come from env vars or a secret manager — never source code,
  never committed `.env` files.
- Keep them out of logs and tracebacks: a type whose `repr` hides the value
  (`pydantic.SecretStr`, or a dataclass field with `repr=False`).
- `secrets` (not `random`) for tokens and nonces; `hmac.compare_digest` to
  compare signatures.

```python
@dataclass(frozen=True, slots=True)
class ApiCredentials:
    key: str
    secret: str = field(repr=False)
```

## Logging

- `log = logging.getLogger(__name__)` per module; configure handlers once
  in `main()` (`logging.basicConfig` or `logging.config.dictConfig`).
- Services: structured logs, one event per line (JSON formatter or
  `structlog`) with stable keys, so they can be searched and aggregated.
- Levels mean something: `DEBUG` detail, `INFO` lifecycle events,
  `WARNING` recoverable trouble, `ERROR` needs a human; `log.exception`
  inside `except` blocks to keep the traceback.
- Rate-limit or aggregate noisy messages instead of logging every event.

## Reliability patterns

- **Idempotency**: state-changing requests carry a client-generated ID
  (`uuid.uuid7()`), persisted before sending, so a retry after a timeout
  can be reconciled instead of duplicated.
- **Retries** only for idempotent or deduplicated operations, with
  exponential backoff + jitter and a cap. Respect `Retry-After`.
- **Rate limits**: client-side token bucket on `time.monotonic()`.
- **Validate at the boundary**: parse external messages into typed objects
  immediately; reject or log malformed ones.
- **Health**: separate liveness (process up) from readiness (dependencies
  connected, data fresh).

## Safety idioms

- SQL: always parameterized queries (`cursor.execute(sql, params)`), never
  string formatting.
- `yaml.safe_load`, never `yaml.load` on untrusted input; never unpickle
  data you didn't produce.
- `subprocess.run([...], check=True)` with a list; no `shell=True` with
  external input.
- `tempfile.TemporaryDirectory()` / `NamedTemporaryFile` instead of
  hand-made temp paths.
- Atomic file writes: write to a temp file in the same directory, then
  `Path.replace()`.
- HTTP clients: explicit timeouts on every call; keep TLS verification on.

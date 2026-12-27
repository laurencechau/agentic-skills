# Errors

Good error handling makes failures loud, specific, and actionable. Bad error
handling turns bugs into silent wrong answers.

## Rules of thumb

1. **Catch narrowly.** Wrap only the line that can raise, catch only the
   exception you expect.

   ```python
   # Avoid
   try:
       config = load_config(path)
       server = start(config)
   except Exception:
       pass

   # Prefer
   try:
       config = load_config(path)
   except FileNotFoundError:
       config = Config.default()
   server = start(config)
   ```

2. **Never swallow silently.** If you catch, you either recover meaningfully,
   add context and re-raise, or log at a boundary. `except: pass` hides bugs.

3. **Broad catches belong at boundaries only** — CLI `main`, HTTP handler,
   job/worker loop — and they log with traceback:

   ```python
   except Exception:
       log.exception("job %s failed", job.id)
   ```

4. **Chain causes** so tracebacks show the root:
   `raise ConfigError(f"invalid port {raw!r}") from exc`.
   Use `from None` only when the original is truly noise.

5. **Messages say what and with which value**: `f"unknown region {region!r}; expected one of {sorted(REGIONS)}"`.

## EAFP vs LBYL

Python favours EAFP (try it, handle failure) when checking first is racy or
duplicates work:

```python
try:
    value = cache[key]
except KeyError:
    value = cache[key] = compute(key)
```

LBYL (`if`) is fine when the check is cheap, non-racy and clearer — e.g.
validating arguments, or `dict.get(key, default)`.

## Exception design for libraries

```python
class StorageError(Exception):
    """Base for all errors raised by this package."""

class ObjectNotFound(StorageError):
    def __init__(self, key: str) -> None:
        super().__init__(f"object not found: {key!r}")
        self.key = key
```

- One base class per package; callers can catch it wholesale.
- Subclass built-ins when semantics match (`class InvalidInput(ValueError)`).
- Raise `ValueError`/`TypeError` for bad arguments, `NotImplementedError` for
  abstract stubs; don't invent new exceptions where built-ins fit.

## Validation

- Validate at boundaries (input parsing, `__post_init__`), not everywhere.
- Don't use `assert` for input validation — it is stripped with `-O`. Use it
  for internal invariants only.

## Cleanup

- `with` statements and `contextlib.ExitStack` instead of `try/finally` where
  possible.
- `finally` for cleanup that must always happen; never `return` inside
  `finally` (it swallows exceptions).

## ExceptionGroup

Concurrent code (`asyncio.TaskGroup`) can raise several errors at once:

```python
try:
    async with asyncio.TaskGroup() as tg: ...
except* TimeoutError as eg:
    log.warning("%d requests timed out", len(eg.exceptions))
```

Use `add_note()` to attach context to an exception without wrapping it.

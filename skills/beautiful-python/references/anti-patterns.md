# Anti-pattern catalog

Each entry: the smell, the fix, and why it matters. Many are caught by ruff
rules (noted in brackets) — another reason to run it.

## Contents

1. Mutable default arguments
2. Bare / blind except
3. Index-based loops
4. Dicts as records
5. Stringly-typed constants
6. Type checks with `type()` and comparisons with None/True
7. Manual resource handling
8. os.path and missing encodings
9. print debugging in library code
10. Naive datetimes
11. Shell injection via subprocess
12. Flag arguments and god functions
13. Wildcard imports and import-time side effects
14. Reinventing the standard library
15. Over-engineering
16. Late-binding closures
17. Aliased nested lists
18. Mutating while iterating
19. `is` with literals
20. Floats for money / float equality
21. Shadowing built-ins
22. `return` in `finally`
23. `lru_cache` on methods
24. Fire-and-forget tasks and unbounded queues

---

### 1. Mutable default arguments [B006]

```python
def add(item, bucket=[]):        # one list shared by every call
    bucket.append(item)
    return bucket
```
```python
def add(item: str, bucket: list[str] | None = None) -> list[str]:
    bucket = [] if bucket is None else bucket
    bucket.append(item)
    return bucket
```
Defaults are evaluated once, at definition time.

### 2. Bare / blind except [E722, BLE001, S110]

```python
try:
    data = json.loads(raw)
except:
    data = {}
```
```python
try:
    data = json.loads(raw)
except json.JSONDecodeError as exc:
    raise InvalidPayload("body is not valid JSON") from exc
```
Bare `except` also catches `KeyboardInterrupt` and hides real bugs.

### 3. Index-based loops

```python
for i in range(len(names)):
    print(i, names[i], scores[i])
```
```python
for i, (name, score) in enumerate(zip(names, scores, strict=True)):
    print(i, name, score)
```
`strict=True` catches length mismatches instead of silently truncating.

### 4. Dicts as records

```python
user = {"name": n, "emial": e}       # typo goes unnoticed
```
```python
user = User(name=n, email=e)         # checker and runtime catch it
```

### 5. Stringly-typed constants

```python
if order["status"] == "shiped": ...
```
```python
if order.status is Status.SHIPPED: ...
```

### 6. `type()` checks and None/bool comparisons [E721, E711, E712]

`type(x) == dict` → `isinstance(x, dict)` (respects subclasses).
`x == None` → `x is None`. `if flag == True:` → `if flag:`.
But beware `if not x:` when `0` or `""` are valid values — then use
`if x is None:`.

### 7. Manual resource handling [SIM115]

```python
f = open(path)
data = f.read()
f.close()                 # skipped if read() raises
```
```python
data = path.read_text(encoding="utf-8")
```

### 8. os.path and missing encodings [PTH, PLW1514]

`os.path.join(d, "a.txt")` → `d / "a.txt"`;
`os.path.exists(p)` → `p.exists()`;
`glob.glob` → `Path.glob`. Text I/O without `encoding=` depends on the
platform locale and breaks on Windows.

### 9. print in library code [T201]

Use `log = logging.getLogger(__name__)`; configure handlers once in `main()`.
`print` is fine for a CLI's actual output.

### 10. Naive datetimes [DTZ]

`datetime.now()` / `utcnow()` → `datetime.now(UTC)`. Store and compute in
UTC; convert to local time only for display.

### 11. Shell injection [S602, S603]

```python
subprocess.run(f"git log {branch}", shell=True)
```
```python
subprocess.run(["git", "log", branch], check=True, capture_output=True, text=True)
```

### 12. Flag arguments and god functions

```python
def export(data, csv=False, json=False, compress=False, upload=False): ...
```
Split into focused functions (`to_csv`, `to_json`, `compress`, `upload`) and
compose them; if options are needed, make them keyword-only and use an Enum
for mutually exclusive choices.

### 13. Wildcard imports, import-time side effects [F403]

`from x import *` hides where names come from. Modules that connect to
databases or read env vars on import are hard to test — move that into
functions called from `main()`.

### 14. Reinventing the standard library

Hand-written counters, groupers, chunkers, path splitting,
CSV parsing with `split(",")`, JSON via string building — use `Counter`,
`itertools.groupby`/`batched`, `pathlib`, `csv`, `json`.

### 15. Over-engineering
16. Late-binding closures
17. Aliased nested lists
18. Mutating while iterating
19. `is` with literals
20. Floats for money / float equality
21. Shadowing built-ins
22. `return` in `finally`
23. `lru_cache` on methods
24. Fire-and-forget tasks and unbounded queues

Abstract base classes with one implementation, factories for one type,
classes that wrap a single function, configuration for things that never
change. Python favours the simplest thing that works; add abstraction when a
second real use appears.

### 16. Late-binding closures [B023]

```python
handlers = [lambda: print(sym) for sym in symbols]   # all print the last symbol
```
```python
handlers = [functools.partial(print, sym) for sym in symbols]
```
Closures capture variables, not values; the loop variable is read when the
function runs.

### 17. Aliased nested lists

`grid = [[0] * 3] * 3` creates three references to *one* row. Use
`[[0] * 3 for _ in range(3)]`.

### 18. Mutating while iterating [B909]

Removing items from a list or dict while looping over it skips elements or
raises. Build a new collection (`{k: v for k, v in d.items() if keep(v)}`)
or iterate over a copy (`for k in list(d):`).

### 19. `is` with literals [F632]

`x is 1000` / `s is "BUY"` depend on interning and can fail. `is` is only
for singletons (`None`, `True`, `False`, sentinels, enum members); use `==`
for values.

### 20. Floats for money / float equality

`0.1 + 0.2 == 0.3` is `False`. Prices, quantities and balances use
`Decimal` (built from `str`) or integer ticks; analytics floats are
compared with `math.isclose`. See `numbers-and-time.md`.

### 21. Shadowing built-ins [A001, A002]

Naming variables `id`, `type`, `list`, `dir`, `input`, `hash`, `max`
breaks the built-in for the rest of the scope and confuses readers. Use
`order_id`, `kind`, `items`, `directory`.

### 22. `return` in `finally` [B012]

A `return`, `break` or `continue` inside `finally` silently discards any
in-flight exception (and is a `SyntaxWarning` in 3.14). Keep `finally` for
cleanup only.

### 23. `lru_cache` on methods [B019]

`@lru_cache` on a method caches `self` in a global cache, keeping every
instance alive forever. Cache in the instance (`cached_property`, a dict
attribute) or on a module-level pure function.

### 24. Fire-and-forget tasks and unbounded queues [RUF006]

`asyncio.create_task(work())` without keeping the task means exceptions
vanish and the task may be garbage-collected. `asyncio.Queue()` without
`maxsize` grows without bound when consumers fall behind. Use a
`TaskGroup` and bounded queues. See `concurrency.md`.

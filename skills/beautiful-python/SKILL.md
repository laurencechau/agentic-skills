---
name: beautiful-python
description: How to write idiomatic, modern (3.14+), well-typed Python that reads like it was written by an experienced Pythonista. Use this skill whenever you write, edit, refactor, or review Python code — scripts, CLIs, libraries, services, notebooks-turned-modules, tests — even if the user never says "idiomatic" or "clean". Also use it when setting up a Python project (uv, ruff, pyright, pyproject.toml), building long-running services (workers, websocket clients, APIs), handling money or timestamps, writing asyncio or pytest code, or when asked to make Python code "better", "more Pythonic", faster, or easier to maintain.
---

# Beautiful Python

The goal is code that a strong Python reviewer would approve without comments:
obvious to read, honest about its types, explicit about its data, and boring in
the best way. Python rewards clarity over cleverness — "readability counts" is
not a slogan, it is the main engineering constraint, because code is read far
more often than it is written, frequently by someone (or some agent) with less
context than you have now.

Target **Python 3.14+** and use its idioms freely — new projects declare
`requires-python = ">=3.14"`. Match an existing
codebase's conventions when they are reasonable; consistency within a project
beats personal preference.

## Workflow

1. **Look before writing.** In an existing project, skim neighbouring modules,
   `pyproject.toml`, and the test layout so new code fits in.
2. **Model the data first.** Decide what the nouns are (dataclasses, enums)
   before writing the verbs (functions). Most messy Python is messy because
   data is passed around as anonymous dicts and tuples.
3. **Write small, typed functions** with clear inputs and outputs.
   If the code handles money or timestamps, read
   `references/numbers-and-time.md` first; if it runs as a long-lived
   service (streams, websockets, workers), read `references/concurrency.md`
   and `references/services-and-security.md`. These are where the costly,
   silent bugs live.

This skill is the foundation. Related skills build on it: `trading-systems`
for market data, orders, risk and backtesting; `data-analysis` for
dataframes, statistics, charts and notebooks. When one of those applies,
use it *together with* this one. If a domain skill sets its own verification
depth (data-analysis does for one-off analyses), follow that.
4. **Verify with tools**, scaled to the task:
   - Inside a uv project: `uv run ruff format`, `uv run ruff check --fix`,
     `uv run pyright`, `uv run pytest`.
   - A standalone script (no `pyproject.toml`): `uvx ruff format <file>`,
     `uvx ruff check --fix <file>`, `uvx pyright <file>`, plus one quick
     run on sample input if it's cheap.
   Fix what they report rather than suppressing it; a `# type: ignore` or
   `# noqa` needs a specific code and a reason.

## Match the ceremony to the scope

Idiomatic is not the same as elaborate. A 30-line script wants a few typed
functions, `main()`, and the standard library — not an options dataclass, a
result type, and an exception hierarchy. Those earn their place in libraries
and CLIs that other code will import or that will grow. When the user says
"simple", "quick", or "just a script", take it literally: fewer abstractions,
same quality bar for the code that remains. Add structure when a second real
use or real complexity appears, not in anticipation of it.

## Refactoring existing code

When asked to clean up or refactor, the user is trusting you not to break
anything. "Keep the same behaviour" means callers and users should not be able
to tell the difference, except that the code is better inside.

- **Pin behaviour first.** Before changing anything, write a quick
  characterization test (or comparison script) that runs the old code on
  representative input and records its output; rerun it against the new code.
  Keep it in the deliverable — it is proof, not scaffolding.
- **Keep the public surface.** Function names, parameter order, positional
  vs keyword usage, return values, CLI flags, output format and file ordering
  all stay as they are. Improve internals freely: types, dataclasses, pathlib,
  smaller functions, specific exceptions.
- **Don't add features** (new flags, new options) during a refactor.
- **Fix only clear bugs** — like a mutable default used as a cache, or a bare
  `except` that swallows Ctrl-C — and do it so observable behaviour on normal
  input is unchanged.
- **Suggest, don't apply, breaking improvements.** Things like keyword-only
  flags, timezone-aware timestamps, `Decimal` for money, or stricter
  validation change behaviour; list them as "suggested follow-ups" in your
  reply so the user can choose.

## Core principles

### 1. Make data explicit

Raw dicts with string keys hide structure, defeat type checkers, and let typos
through silently. Give data a shape.

```python
# Avoid
def make_user(name, email):
    return {"name": name, "email": email, "active": True}

# Prefer
@dataclass(frozen=True, slots=True)
class User:
    name: str
    email: str
    active: bool = True
```

- `@dataclass` for records you own; `frozen=True` by default (immutability
  removes a whole class of bugs), drop it only when mutation is the point.
- `enum.Enum` / `StrEnum` instead of magic strings or int constants.
- `TypedDict` only for dicts whose shape is dictated externally (JSON payloads
  you pass through). Validate untrusted input at the boundary (pydantic or
  manual parsing) and convert to your own types immediately.
- `typing.Protocol` for "anything with a `.read()` method" — structural
  interfaces instead of inheritance.

See `references/data-modeling.md` for choosing between these.

### 2. Type the public surface

Every function and method signature gets annotations; locals are usually
inferred. Use modern syntax: `list[str]`, `dict[str, int]`, `X | None`,
`collections.abc.Iterable`/`Sequence`/`Mapping` for parameters (accept the
most general type you need), concrete types for return values. Avoid `Any`;
if you truly don't know, `object` is safer. See `references/typing.md`.

### 3. Functions that do one thing

- Short functions with descriptive verb names; if you need "and" to describe
  it, split it.
- Prefer returning values over mutating arguments.
- In new code, use keyword-only parameters (`*,`) for booleans and optional
  knobs so call sites read clearly (in existing public APIs, see
  "Refactoring" above): `fetch(url, *, timeout=10.0, retries=3)`.
- **Never use mutable default arguments** (`def f(items=[])`) — the default is
  shared across calls. Use `None` and create inside, or `field(default_factory=list)`.
- Guard clauses and early returns beat deeply nested `if`/`else`.
- Module-level code should only define things; put script behaviour behind
  `def main() -> None:` and `if __name__ == "__main__": main()`.

### 4. Iterate the Python way

```python
for i, item in enumerate(items):         # not range(len(items))
for name, score in zip(names, scores, strict=True):
for key, value in mapping.items():
squares = [x * x for x in nums if x > 0] # comprehension for simple map/filter
total = sum(order.price for order in orders)  # generator, no temp list
first, *rest = parts                      # unpacking
```

- Comprehensions for simple transforms; once they need nested conditions or
  side effects, write a normal loop — clarity wins.
- Generators (`yield`) for streams and large data; `itertools` (`chain`,
  `groupby`, `pairwise`, `batched`, `islice`) and `collections` (`Counter`,
  `defaultdict`, `deque`) before hand-rolled versions.
- `any()` / `all()` instead of flag-setting loops.
- `match` statements when dispatching on structure or enum variants, not as a
  fancy `if`/`elif` over simple values.

### 5. Handle errors precisely

- Catch the specific exception you expect, as narrowly as possible. Never bare
  `except:`; `except Exception:` only at top-level boundaries (CLI main,
  request handler, worker loop) where you log and recover.
- EAFP ("easier to ask forgiveness") is idiomatic when it avoids races:
  `try: open(path)` beats `if path.exists(): open(path)`.
- Chain causes: `raise ConfigError(f"bad port {raw!r}") from exc`.
- Define a small exception hierarchy for libraries (`class AppError(Exception)`
  and subclasses) so callers can catch your errors specifically.
- Don't use exceptions for normal control flow, and don't return `None` to
  signal an error the caller is likely to ignore.

See `references/errors.md`.

### 6. Manage resources and I/O cleanly

- `with` for anything that must be closed or released (files, locks,
  connections, temp dirs). Write your own with `contextlib.contextmanager`.
- `pathlib.Path` instead of `os.path` string juggling:
  `Path(base) / "data" / "x.json"`, `.read_text(encoding="utf-8")`.
- Always pass `encoding="utf-8"` when reading/writing text.
- `logging.getLogger(__name__)` in libraries, never `print` for diagnostics.
  Use lazy formatting: `log.info("loaded %d rows", n)`.
- f-strings for all other formatting; `!r` for values in error messages.

### 7. Prefer the standard library, then well-known packages

Before writing helpers, check `itertools`, `functools` (`cache`, `partial`,
`singledispatch`), `collections`, `contextlib`, `dataclasses`, `pathlib`,
`datetime` (use timezone-aware datetimes: `datetime.now(UTC)`), `enum`,
`argparse`, `json`, `tomllib`, `subprocess.run(..., check=True)`. Add a
dependency only when it clearly earns its place.

### 8. Naming and layout

PEP 8 names: `snake_case` functions/variables, `PascalCase` classes,
`UPPER_SNAKE` constants, `_leading_underscore` for private. Names should say
what something *is*, not its type (`users`, not `user_list`). Imports at top,
grouped stdlib / third-party / local (ruff sorts them). Absolute imports.
Docstrings on public modules, classes and functions — say what and why, not
restate the signature. Comments explain *why*; code explains *what*.

### 9. Use the modern language (3.12–3.14)

- Generics with PEP 695 syntax: `def first[T](xs: Iterable[T]) -> T`,
  `class Box[T]:`, and aliases with `type Pair[T] = tuple[T, T]` — no
  `TypeVar` or `TypeAlias` boilerplate.
- Annotations are evaluated lazily (3.14), so forward references just work:
  never add `from __future__ import annotations` or quote class names.
- `@typing.override` on methods that override a base class;
  `@warnings.deprecated("use x")` to deprecate APIs; `typing.TypeIs` for
  narrowing predicates.
- `except ValueError, TypeError:` without parentheses is valid when there is
  no `as` clause; keep parentheses when you bind the exception.
- t-strings (`t"..."`, `string.templatelib.Template`) when interpolated values
  must be escaped or processed (SQL, HTML, shell) — never f-strings there.
- Standard library additions worth reaching for: `itertools.batched`,
  `Path.walk()`, `Path.copy()` / `Path.move()`, `copy.replace()`,
  `uuid.uuid7()` for time-ordered IDs, `compression.zstd`.
- Never `return`/`break`/`continue` inside `finally` — it silently swallows
  exceptions and is a `SyntaxWarning` in 3.14.

## Quick anti-pattern checklist

Before finishing, scan your code for these. Each has a better idiom
(details and more in `references/anti-patterns.md`):

| Smell | Prefer |
|---|---|
| `def f(x=[])` / `x={}` | `None` default or `default_factory` |
| bare `except:` / `except Exception: pass` | specific exception, log or re-raise |
| `range(len(xs))` | `enumerate`, `zip` |
| `os.path.join`, `open()` without encoding | `pathlib.Path`, `encoding="utf-8"` |
| dicts as records | `@dataclass` / `Enum` |
| `type(x) == Foo` | `isinstance(x, Foo)` |
| `== None`, `== True` | `is None`, plain truthiness |
| `print` for logging | `logging.getLogger(__name__)` |
| string concatenation in loops | `"".join(...)` or f-string |
| `from module import *` | explicit imports |
| `datetime.now()` naive | `datetime.now(UTC)` |
| `subprocess` with `shell=True` + user input | list args, `check=True` |
| huge function with flags | several small functions |
| `float` for prices / `==` on floats | `Decimal` from `str` or integer ticks; `math.isclose` |
| `time.time()` for timeouts/latency | `time.monotonic()` |
| `create_task` without keeping it, `Queue()` unbounded | `TaskGroup`, `Queue(maxsize=...)` |
| loop variable captured in lambda | `functools.partial` or default-arg binding |
| `id`, `type`, `list`, `dir` as variable names | descriptive names |
| secrets in code or `repr` | env/secret manager, `field(repr=False)` |

## Reference files

Read only what the task needs:

Language and design:
- `references/everyday-idioms.md` — strings/f-string specs, dicts, sorting, walrus, `match` on JSON, regex, functional tools
- `references/data-modeling.md` — dataclass vs NamedTuple vs TypedDict vs Pydantic vs Enum vs Protocol
- `references/classes.md` — dunder protocols, properties, Enum state machines, writing decorators and context managers
- `references/typing.md` — PEP 695 generics, narrowing, `TypeIs`, `@override`, pyright tips
- `references/errors.md` — exception design, EAFP, `ExceptionGroup`
- `references/anti-patterns.md` — 24 before/after entries, including classic gotchas

Applications and services:
- `references/concurrency.md` — asyncio `TaskGroup`, timeouts, cancellation; long-running services (reconnect with backoff, heartbeats, bounded queues, graceful shutdown); threads, processes, free-threading, subinterpreters
- `references/numbers-and-time.md` — `Decimal` for money, float comparison, rounding, aware UTC timestamps, monotonic clocks, epoch ints, IDs
- `references/services-and-security.md` — config, secrets, structured logging, idempotency, retries, rate limits, health checks, safe I/O

Quality and tooling:
- `references/testing.md` — pytest idioms: fixtures, parametrize, `tmp_path`, fakes at boundaries
- `references/performance.md` — measure first, data structures, generators, caching
- `references/project-layout.md` — uv, src layout, `pyproject.toml`, ruff and pyright config

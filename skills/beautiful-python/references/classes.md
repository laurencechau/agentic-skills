# Classes, the data model, decorators, and context managers

## Contents

1. When to write a class
2. Make objects behave like built-ins (dunder methods)
3. Properties and attributes
4. State machines with Enum + match
5. Writing decorators
6. Writing context managers

---

## 1. When to write a class

Write a class when data and the operations on it belong together, or when
something has state that changes over a lifetime (a connection, a cache,
a session). Don't write a class for a bag of functions (use a module)
or for a single method plus `__init__` (use a function or
`functools.partial`). Prefer composition — a `Service` *has* a
`Client` — over inheritance; inherit only for genuine "is-a" with shared
behaviour.

## 2. Make objects behave like built-ins

Python code reads best when your objects work with the language's own
syntax. Implement the protocol instead of inventing method names:

| You want | Implement | Instead of |
|---|---|---|
| Useful debug output | `__repr__` (dataclasses do this) | `.describe()` |
| `len(book)` | `__len__` | `.size()` |
| `for level in book` | `__iter__` (often a generator) | `.get_levels()` |
| `symbol in watchlist` | `__contains__` | `.has(symbol)` |
| `book[price]` | `__getitem__` | `.get_level(price)` |
| `if position:` | `__bool__` (or `__len__`) | `.is_empty()` |
| Equality / hashing | `__eq__` + `__hash__` (or `@dataclass(frozen=True)`) | `.equals()` |
| Sorting | `__lt__` + `@functools.total_ordering`, or `order=True` on a dataclass | custom compare funcs |
| `with resource:` | `__enter__`/`__exit__` (or `@contextmanager`) | `.open()` / `.close()` |

```python
class OrderBookSide:
    def __init__(self) -> None:
        self._levels: dict[Decimal, Decimal] = {}

    def __len__(self) -> int:
        return len(self._levels)

    def __iter__(self) -> Iterator[tuple[Decimal, Decimal]]:
        yield from sorted(self._levels.items())

    def __contains__(self, price: object) -> bool:
        return price in self._levels
```

Return `NotImplemented` (not `False`) from binary dunders when the other
operand's type is unsupported. Don't override operators to mean something
surprising.

## 3. Properties and attributes

- Plain public attributes first; there are no Java-style getters/setters.
  Convert to `@property` later without changing callers.
- `@property` for cheap derived values (`mid_price`, `notional`);
  `functools.cached_property` for expensive ones on non-slotted classes.
- A leading underscore marks internals. Name mangling (`__x`) is rarely
  needed.
- `__slots__` (or `@dataclass(slots=True)`) for classes with many instances
  (ticks, levels) — saves memory and catches typos.
- `@classmethod` for alternate constructors (`Order.from_api(raw) -> Self`);
  `@staticmethod` rarely — a module-level function is usually clearer.
- Mark overriding methods with `@typing.override`.

## 4. State machines with Enum + match

Lifecycles (order status, connection state) are explicit state machines,
not loose strings and booleans:

```python
class OrderStatus(StrEnum):
    NEW = auto()
    ACCEPTED = auto()
    PARTIALLY_FILLED = auto()
    FILLED = auto()
    CANCELLED = auto()
    REJECTED = auto()

ALLOWED: Final[dict[OrderStatus, frozenset[OrderStatus]]] = {
    OrderStatus.NEW: frozenset({OrderStatus.ACCEPTED, OrderStatus.REJECTED}),
    OrderStatus.ACCEPTED: frozenset({OrderStatus.PARTIALLY_FILLED, OrderStatus.FILLED, OrderStatus.CANCELLED}),
    OrderStatus.PARTIALLY_FILLED: frozenset({OrderStatus.PARTIALLY_FILLED, OrderStatus.FILLED, OrderStatus.CANCELLED}),
    OrderStatus.FILLED: frozenset(),
    OrderStatus.CANCELLED: frozenset(),
    OrderStatus.REJECTED: frozenset(),
}

def transition(order: Order, new: OrderStatus) -> Order:
    if new not in ALLOWED[order.status]:
        raise InvalidTransition(f"{order.id}: {order.status} -> {new}")
    return dataclasses.replace(order, status=new)
```

A transition table makes illegal states unrepresentable and is trivially
testable. Use `match` with `assert_never` where each state needs different
handling.

## 5. Writing decorators

```python
import functools
from collections.abc import Callable

def retry[**P, R](attempts: int = 3) -> Callable[[Callable[P, R]], Callable[P, R]]:
    def decorate(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            for _ in range(attempts - 1):
                try:
                    return func(*args, **kwargs)
                except TransientError:
                    log.warning("%s failed, retrying", func.__name__)
            return func(*args, **kwargs)        # last attempt: let it raise
        return wrapper
    return decorate
```

- Always `functools.wraps` — keeps name, docstring and signature for
  logging, debugging and tests.
- Type with `[**P, R]` (ParamSpec) so callers keep full type checking.
- Async functions need an async wrapper (`async def wrapper` + `await`).
- Keep decorators for genuinely cross-cutting concerns (timing, retries,
  caching, registration); hidden control flow is costly to read.
- Only retry operations that are safe to repeat (idempotent) — retrying an
  order submission can double the position.

## 6. Writing context managers

Anything with setup/teardown is a context manager, so callers can't forget
the teardown:

```python
from contextlib import contextmanager, asynccontextmanager

@contextmanager
def timed(label: str) -> Iterator[None]:
    start = time.perf_counter()
    try:
        yield
    finally:
        log.debug("%s took %.3fs", label, time.perf_counter() - start)

@asynccontextmanager
async def connected(url: str) -> AsyncIterator[Connection]:
    conn = await Connection.open(url)
    try:
        yield conn
    finally:
        await conn.close()
```

`contextlib.ExitStack` / `AsyncExitStack` manage a dynamic number of
resources; `contextlib.suppress(FileNotFoundError)` replaces
`try/except: pass` for a single expected exception; `contextlib.chdir`
replaces manual `os.chdir` pairs.

# Data modeling

Choosing the right container makes the rest of the code simpler. The question
is always: *who owns this shape, and does it change?*

## Decision guide

| You have… | Use |
|---|---|
| A record your code owns (config, domain object, result) | `@dataclass(frozen=True, slots=True)` |
| A record that must be mutated in place (builder, accumulator) | `@dataclass(slots=True)` |
| A fixed set of named choices | `enum.Enum`, `StrEnum` (if it must serialize as str), `IntFlag` for bit flags |
| A dict whose shape comes from outside (JSON you pass through untouched) | `TypedDict` |
| Untrusted external input that needs validation/coercion | Pydantic model (if already a dependency) or a parse function returning a dataclass |
| A small immutable tuple-like value that is unpacked positionally | `NamedTuple` (rarely better than a frozen dataclass) |
| "Anything that has these methods" | `typing.Protocol` |
| Shared behaviour with real "is-a" semantics | ABC / inheritance — use sparingly |

## Dataclasses

```python
from dataclasses import dataclass, field

@dataclass(frozen=True, slots=True)
class Order:
    id: str
    items: tuple[LineItem, ...]          # tuple keeps frozen meaningful
    tags: frozenset[str] = frozenset()
    notes: list[str] = field(default_factory=list)   # never `= []`

    @property
    def total(self) -> Decimal:
        return sum((i.price * i.qty for i in self.items), Decimal(0))
```

- `frozen=True`: hashable, safe to share, no accidental mutation. Use
  `dataclasses.replace(order, tags=...)` to derive a modified copy.
- `slots=True`: less memory, catches attribute typos.
- `kw_only=True` when there are many fields, so construction is self-documenting.
- Validate invariants in `__post_init__` and raise `ValueError` with a clear
  message.
- Alternate constructors as classmethods returning `Self`
  (`def from_json(cls, raw: Mapping[str, object]) -> Self:`) — no need for
  quoted class names.
- Derived values as `@property` (or `functools.cached_property` on non-slotted,
  non-frozen classes when expensive).
- Use `Decimal` for money, never `float`.

## Enums

```python
from enum import StrEnum, auto

class Status(StrEnum):
    PENDING = auto()
    SHIPPED = auto()
    CANCELLED = auto()

match order.status:
    case Status.PENDING: ...
    case Status.SHIPPED | Status.CANCELLED: ...
```

Use `typing.assert_never` in the fallthrough branch to get exhaustiveness
checking from pyright.

## Parse at the boundary

Convert untyped input (JSON, CSV rows, env vars, CLI args) into typed objects
in one place, as early as possible. Everything inside the boundary then works
with trustworthy types and needs no defensive `.get()` chains.

```python
def parse_user(raw: Mapping[str, object]) -> User:
    try:
        name = raw["name"]
        email = raw["email"]
    except KeyError as exc:
        raise InvalidUser(f"missing field {exc.args[0]!r}") from exc
    if not isinstance(name, str) or not isinstance(email, str):
        raise InvalidUser("name and email must be strings")
    return User(name=name, email=email)
```

## Protocols over base classes

```python
class Notifier(Protocol):
    def send(self, to: str, message: str) -> None: ...

def alert_admins(notifier: Notifier, admins: Iterable[str]) -> None: ...
```

Any object with a matching `send` works — including test fakes — with no
inheritance coupling.

## Avoid

- Classes that are just a bag of functions — use a module.
- Classes with one method plus `__init__` — that's a function (maybe with
  `functools.partial`).
- Deep inheritance hierarchies; prefer composition.
- Getters/setters — use plain attributes, add `@property` later if needed.

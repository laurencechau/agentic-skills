# Typing

Types are documentation that the checker verifies. The policy: **every public
function and method signature is fully annotated**; locals are inferred unless
inference fails or an annotation genuinely helps the reader. Code should pass
`pyright` (standard mode) cleanly.

## Modern syntax (3.14+)

```python
def load(paths: list[Path], *, limit: int | None = None) -> dict[str, int]: ...
```

- Built-in generics (`list[str]`), not `typing.List`.
- `X | None`, not `Optional[X]`; `A | B`, not `Union`.
- Import abstract types from `collections.abc`: `Iterable`, `Iterator`,
  `Sequence`, `Mapping`, `Callable`, `Awaitable`.
- `typing.Self` for methods returning their own class.
- Annotations are lazily evaluated (PEP 649), so forward references and
  self-referencing classes need no quotes and no `from __future__ import annotations`.
  Use `annotationlib.get_annotations()` if you need to introspect them.

## Parameters general, returns specific

```python
def summarize(values: Iterable[float]) -> list[float]: ...   # accepts lists, tuples, generators
def index_by_id(users: Sequence[User]) -> dict[str, User]: ...
```

Accepting `Iterable`/`Sequence`/`Mapping` makes functions reusable; returning
concrete types tells callers exactly what they get.

## Generics

```python
def first[T](items: Iterable[T], default: T) -> T:
    return next(iter(items), default)

class Stack[T]:
    def __init__(self) -> None:
        self._items: list[T] = []

type Outcome = int | Exception          # type alias
type Pair[T] = tuple[T, T]              # generic alias
```

Use PEP 695 syntax, not `TypeVar(...)` / `TypeAlias`. Bounds and defaults:
`def clamp[N: (int, float)](x: N, lo: N, hi: N) -> N`, `class Box[T = str]:`.

## Narrowing instead of casting

```python
def name_of(user: User | None) -> str:
    if user is None:
        return "anonymous"
    return user.name          # pyright knows user is User here
```

- `isinstance`, `is None`, `match`, and early returns narrow types.
- `typing.assert_never(x)` for exhaustive enum/union handling.
- `cast()` only when you know something the checker cannot; prefer fixing the
  types.
- `TypeIs` for reusable narrowing predicates (prefer it over `TypeGuard`).
- `@override` on overriding methods so renames in the base class are caught.
- `ReadOnly[...]` for `TypedDict` keys that must not be mutated.

## Useful tools

- `Literal["r", "w"]` for small sets of allowed string values (or an Enum).
- `Final` for module constants: `MAX_RETRIES: Final = 3`.
- `@overload` when the return type depends on argument values — sparingly.
- `Callable[[int], str]` for callbacks; a `Protocol` with `__call__` when the
  callback has keyword args.
- `NewType("UserId", str)` to stop mixing semantically different strings.

## Escape hatches

- Avoid `Any`; it silently disables checking. Use `object` for "anything"
  and narrow before use.
- `# type: ignore[code]` / `# pyright: ignore[rule]` must name the rule and
  ideally explain why on the same line.
- Untyped third-party libraries: check for `types-*` stubs before ignoring.

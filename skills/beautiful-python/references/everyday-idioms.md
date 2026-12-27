# Everyday idioms

Small, line-level choices that make Python read naturally.

## Contents

1. Expressions and control flow
2. Strings and formatting
3. Dicts and sets
4. Sorting, min/max, grouping
5. Functional tools
6. Regular expressions
7. Unpacking

---

## 1. Expressions and control flow

```python
if 0 <= idx < len(levels): ...                      # chained comparison
status = "up" if change > 0 else "down"             # simple conditional only
while (msg := await ws.recv()) is not None: ...     # walrus: assign in condition
if (m := PATTERN.fullmatch(line)) is not None: ...
```

- Use truthiness for containers (`if orders:`), but `is None` when `0`,
  `""` or `Decimal(0)` are valid values — a zero price or zero quantity is
  falsy.
- `for ... else` runs `else` only if the loop didn't `break` — good for
  searches; add a comment, it surprises readers.
- `try ... else` keeps the "success" code out of the `try` block so you
  don't accidentally catch its errors.
- Don't nest conditional expressions; don't use the walrus where a plain
  assignment on the line above is clearer.

## 2. Strings and formatting

```python
f"{price:,.2f}"          # 12,345.68
f"{ratio:.2%}"           # 12.35%
f"{qty:>10}"             # right-align in 10 chars
f"{ts:%Y-%m-%d %H:%M}"   # datetime format spec
f"{order=}"              # debug: "order=Order(...)"
f"{symbol!r}"            # repr — use in error messages
```

- `str.removeprefix` / `removesuffix` instead of slicing by length;
  `startswith(("a", "b"))` accepts a tuple.
- `base, _, quote = "BTC/USDT".partition("/")` — never fails, unlike
  `split` + unpacking.
- `"".join(parts)` to build strings; `textwrap.dedent` for multi-line
  literals.
- Use t-strings (`t"..."`) or library parameterization — never f-strings —
  when values end up in SQL, HTML or shell commands.
- In logging calls, pass args (`log.info("filled %s", oid)`), not f-strings,
  so formatting is skipped when the level is off.

## 3. Dicts and sets

```python
merged = defaults | overrides                 # new dict, right side wins
config |= env_overrides                       # in-place merge
price = last_prices.get(symbol)               # None if absent
by_symbol = {o.symbol: o for o in orders}     # dict comprehension
counts = Counter(t.symbol for t in trades)
groups: defaultdict[str, list[Trade]] = defaultdict(list)
```

- `d.get(k, default)` for lookups with a fallback; `d.setdefault(k, [])`
  only when you need the stored object back — otherwise `defaultdict`.
- Iterate `d.items()` when you need both; `for k in d` for keys.
- Don't mutate a dict or list while iterating it; iterate over a copy
  (`list(d)`) or build a new one.
- Sets for membership and de-duplication; `dict.fromkeys(xs)` to
  de-duplicate while keeping order.
- `match` with mapping patterns to destructure parsed JSON messages:

```python
match msg:
    case {"type": "trade", "price": price, "size": size}:
        on_trade(Decimal(price), Decimal(size))
    case {"type": "heartbeat"}:
        pass
    case {"type": other}:
        log.debug("ignoring %s", other)
```

## 4. Sorting, min/max, grouping

```python
from operator import attrgetter, itemgetter

orders.sort(key=attrgetter("created_at"))                 # in place
top = sorted(positions, key=attrgetter("pnl"), reverse=True)[:5]
best = max(quotes, key=attrgetter("bid"), default=None)
largest = heapq.nlargest(10, trades, key=attrgetter("size"))
rows.sort(key=lambda r: (r.symbol, -r.size))              # multi-key
```

- `key=` functions, never `cmp`; sorting is stable, so you can sort in
  multiple passes.
- `min`/`max` with `default=` for possibly-empty inputs.
- `itertools.groupby` only groups *consecutive* items — sort by the same
  key first, or use a `defaultdict(list)`.

## 5. Functional tools

- `functools.partial(send, venue="NYSE")` to pre-fill arguments instead of
  a wrapper `lambda` or `def`.
- `functools.singledispatch` to dispatch on argument type instead of
  `isinstance` ladders.
- `functools.cache` / `lru_cache(maxsize=...)` for pure functions only —
  and never on methods of long-lived objects (it keeps `self` alive).
- `lambda` for tiny inline keys; anything with a name or more than one
  expression is a `def`.
- Comprehensions over `map`/`filter` with lambdas. `reduce` is almost
  always clearer as a loop or `sum`/`math.prod`.

## 6. Regular expressions

```python
SYMBOL = re.compile(r"(?P<base>[A-Z]+)/(?P<quote>[A-Z]+)")   # module level, raw string

if (m := SYMBOL.fullmatch(text)) is not None:
    base, quote = m["base"], m["quote"]
```

- Raw strings (`r"..."`) always; named groups for readability;
  `fullmatch` to validate whole strings (`match` only anchors the start).
- `re.VERBOSE` with comments for anything non-trivial.
- Prefer string methods (`startswith`, `partition`, `split`) when they
  suffice.

## 7. Unpacking

```python
bid, ask = quote.bid, quote.ask
first, *rest = levels
head, *_, last = candles
for symbol, (bid, ask) in quotes.items(): ...
a, b = b, a                                    # swap
call(*args, **kwargs)
```

Use `_` for values you intentionally ignore.

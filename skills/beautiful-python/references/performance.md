# Performance

Write clear code first; optimize what measurement shows is slow. Most Python
slowness comes from the wrong algorithm or data structure, or from doing I/O
one item at a time — not from micro-level syntax.

## Measure first

- `python -m cProfile -s cumtime script.py` or `py-spy top/record` for real
  programs.
- `python -m timeit` / `%timeit` for micro-benchmarks.
- `tracemalloc` for memory.
Don't guess; record a before/after number when you optimize.

## Data structures

| Need | Use | Avoid |
|---|---|---|
| Membership tests | `set` / `frozenset` / dict keys (O(1)) | `x in list` in a loop (O(n)) |
| Counting | `collections.Counter` | manual dict increments |
| Grouping | `defaultdict(list)` | `if key not in d: d[key] = []` |
| Queue / both-ends | `collections.deque` | `list.pop(0)` (O(n)) |
| Top-k | `heapq.nlargest` | full sort |
| Sorted inserts / lookups | `bisect` | re-sorting |

## Avoid repeated work

- Hoist invariant work out of loops (compile regexes once at module level,
  look up attributes once).
- `functools.cache` / `lru_cache` for pure functions with repeated inputs.
- Build strings with `"".join(parts)`, not `+=` in a loop.
- Batch I/O: one query for N ids instead of N queries; bulk inserts; reuse
  HTTP sessions/clients.

## Stream instead of materialize

Generators and iterators keep memory flat for large inputs:

```python
def read_records(path: Path) -> Iterator[Record]:
    with path.open(encoding="utf-8") as f:
        for line in f:
            yield Record.parse(line)

errors = sum(1 for r in read_records(path) if r.level is Level.ERROR)
```

## Use built-ins and vectorized libraries

Built-ins (`sum`, `min`, `max`, `sorted`, `map` over builtins) run in C.
For numeric arrays use NumPy; for tabular data, pandas or polars — and then
operate on whole columns, never Python loops over rows (`iterrows` is a smell).

## Concurrency

- I/O-bound: asyncio or threads.
- CPU-bound: `concurrent.futures.ProcessPoolExecutor`, or move the hot loop
  into NumPy / a compiled extension.

## Don't

- Don't sacrifice readability for unmeasured nanoseconds.
- Don't use `__slots__`/micro-tricks everywhere "just in case" (though
  `slots=True` on dataclasses is a fine default).

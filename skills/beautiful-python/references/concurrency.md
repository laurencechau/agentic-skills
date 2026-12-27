# Concurrency and long-running services

## Contents

1. Choosing a model
2. asyncio fundamentals (TaskGroup, timeouts, cancellation)
3. Long-running services: supervision, reconnects, backpressure, shutdown
4. Don't block the event loop
5. Threads, processes, free-threading, subinterpreters

---

## 1. Choosing a model

| Workload | Use |
|---|---|
| Many sockets / HTTP calls / websockets, mostly waiting | `asyncio` |
| A few blocking calls (sync SDK, file I/O) inside async code | `asyncio.to_thread` |
| Blocking libraries, moderate concurrency, no async API | `ThreadPoolExecutor` |
| CPU-heavy pure Python (simulations, parsing) | `ProcessPoolExecutor` or `InterpreterPoolExecutor` |
| CPU-heavy numeric work | NumPy / polars (they release the GIL) |
| CPU-parallel threads with shared memory | free-threaded build (`python3.14t`), only if every C extension you use supports it |

Pick one primary model per process. Mixing them ad hoc creates the bugs.

## 2. asyncio fundamentals

### Structured concurrency with TaskGroup

```python
async def fetch_all(urls: Sequence[str]) -> list[Response]:
    async with httpx.AsyncClient(timeout=10) as client:
        async with asyncio.TaskGroup() as tg:
            tasks = [tg.create_task(client.get(u)) for u in urls]
    return [t.result() for t in tasks]
```

- `TaskGroup` over bare `create_task` / `gather`: if one task fails, the
  others are cancelled and errors surface as an `ExceptionGroup`.
- Never fire-and-forget `asyncio.create_task(...)` without keeping a
  reference — the task can be garbage-collected mid-flight and its exception
  is lost. A task nobody awaits is a task nobody notices dying.

### Limit concurrency

```python
sem = asyncio.Semaphore(10)

async def fetch(client: httpx.AsyncClient, url: str) -> Response:
    async with sem:
        return await client.get(url)
```

### Timeouts

```python
async with asyncio.timeout(5):
    data = await ws.recv()
```

Every network await in a service needs a timeout; a silent half-open socket
otherwise hangs forever.

### Cancellation

- Let `CancelledError` propagate. If you catch it for cleanup, re-raise.
- `except Exception` does not catch `CancelledError` (it is a
  `BaseException`), but bare `except:` and `except BaseException:` do — avoid
  them around `await`.
- Put cleanup in `finally` or `async with`.

### Entry point

```python
def main() -> None:
    asyncio.run(amain())
```

One `asyncio.run` at the top; don't create or manage loops manually.
Don't make a function `async` unless it awaits something.

## 3. Long-running services

Stream consumers, workers and API backends run for days. Design for the failures you *will* see: disconnects, stalls, slow consumers,
and restarts.

### Supervise each component

Run independent components (stream reader, writer, processor, HTTP server) as
tasks in one `TaskGroup`. Inside each, a loop that reconnects on expected
failures; unexpected exceptions should propagate and crash the group loudly
rather than leave a zombie process that looks alive.

```python
async def run_stream(url: str, out: asyncio.Queue[Event]) -> None:
    backoff = Backoff(initial=0.5, maximum=30.0)
    while True:
        try:
            async with connect(url) as ws:
                backoff.reset()
                await subscribe(ws)
                while True:
                    async with asyncio.timeout(HEARTBEAT_TIMEOUT):
                        raw = await ws.recv()
                    await out.put(parse_event(raw))
        except (ConnectionClosed, OSError, TimeoutError) as exc:
            delay = backoff.next()
            log.warning("stream %s dropped (%s); reconnecting in %.1fs", url, exc, delay)
            await asyncio.sleep(delay)
```

- **Exponential backoff with jitter** (`random.uniform(0, delay)`) so a fleet
  of clients doesn't reconnect in lockstep; reset after a healthy connection.
- **Heartbeat / staleness timeout**: a socket can stay open while the
  server stops sending. Treat "no message in N seconds" as a disconnect.
- After reconnecting, **resubscribe and resync state** (fetch a snapshot,
  check sequence numbers for gaps) — don't assume continuity.

Domain-specific feed handling (market data, order books) lives in the
`trading-systems` skill.

### Backpressure with bounded queues

```python
events: asyncio.Queue[Event] = asyncio.Queue(maxsize=10_000)
```

Always give queues a `maxsize`. An unbounded queue between a fast producer
and a slow consumer is a memory leak with a delay. Decide explicitly what
happens when full: block the producer (`await put`), drop oldest, or
conflate (keep only the latest value per key — often right for live
views).

### Batch writes

Consumers that persist data should drain in batches (by count or time,
whichever first) and write once per batch — one `INSERT` of 1,000 rows, or one
Parquet row group, instead of 1,000 round trips.

### Graceful shutdown

```python
async def amain() -> None:
    try:
        async with asyncio.TaskGroup() as tg:
            tg.create_task(run_stream(URL, events))
            tg.create_task(run_writer(events, store))
    finally:
        await store.flush()        # don't lose buffered data
```

`asyncio.run` cancels the main task on Ctrl-C; on SIGTERM (containers,
systemd) add `loop.add_signal_handler(signal.SIGTERM, main_task.cancel)`.
Shutdown order: stop accepting input → drain queues (with a timeout) →
flush writers → close connections.

## 4. Don't block the event loop

Inside `async def`, never call blocking functions: `time.sleep`, `requests`,
synchronous DB drivers, large `json.loads`, heavy dataframe work. One
200 ms block delays *every* connection and timer in the process. Use async
libraries (`httpx`, `websockets`, `asyncpg`) or offload:

```python
result = await asyncio.to_thread(compute_report, frame)
```

Enable `PYTHONASYNCIODEBUG=1` (or `asyncio.run(..., debug=True)`) in
development: it logs callbacks that block longer than 100 ms.

## 5. Threads, processes, free-threading, subinterpreters

- `concurrent.futures.ThreadPoolExecutor` for blocking I/O libraries.
  Shared mutable state needs a `threading.Lock`, or better, communicate via
  `queue.Queue`.
- `ProcessPoolExecutor` for CPU-bound work; arguments and results are
  pickled, so pass compact data (arrays, paths), not huge object graphs.
- `concurrent.futures.InterpreterPoolExecutor` (3.14) runs work in isolated
  subinterpreters in the same process — true parallelism with lower overhead
  than processes; same "share by message passing" discipline.
- The free-threaded build (`python3.14t`) removes the GIL. It's officially
  supported in 3.14 but only helps if all compiled dependencies are built for
  it; measure before committing to it.

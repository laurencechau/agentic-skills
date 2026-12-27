# Testing with pytest

Tests are code that documents behaviour. Keep them small, explicit and fast.

## Layout and naming

- `tests/` mirroring the package: `tests/test_parser.py` for `src/pkg/parser.py`.
- Test names describe behaviour: `test_parse_rejects_negative_quantity`.
- One behaviour per test; arrange / act / assert, separated by blank lines.
- Plain `assert` statements — pytest rewrites them into rich failure messages.
  No `self.assertEqual`, no `unittest.TestCase` in new code.

## Parametrize instead of loops or copy-paste

```python
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1h", timedelta(hours=1)),
        ("30m", timedelta(minutes=30)),
        ("0s", timedelta(0)),
    ],
)
def test_parse_duration(raw: str, expected: timedelta) -> None:
    assert parse_duration(raw) == expected
```

Use `pytest.param(..., id="...")` when cases need readable names.

## Errors

```python
def test_rejects_unknown_unit() -> None:
    with pytest.raises(ValueError, match="unknown unit"):
        parse_duration("5y")
```

## Fixtures

- Fixtures for setup that several tests share; keep them in `conftest.py`
  only when used across files.
- Prefer function scope; wider scopes only for expensive, immutable resources.
- Use `yield` fixtures for teardown.
- Built-ins: `tmp_path` (real temp dir — prefer over mocking the filesystem),
  `monkeypatch` (env vars, attributes), `capsys`, `caplog`.

## Mock at the boundaries only

Mock things you don't own and that are slow or nondeterministic: network,
clock, randomness, external services. Don't mock your own pure functions —
call them. Better still, design code so dependencies are passed in (a
`Protocol`), then hand in a small fake class instead of a `MagicMock`:

```python
class FakeClock:
    def __init__(self, now: datetime) -> None:
        self.now_value = now
    def now(self) -> datetime:
        return self.now_value
```

When you must patch, patch where the name is *used*
(`monkeypatch.setattr("pkg.service.http_get", fake)`), and use
`autospec=True` with `unittest.mock`.

## Async tests

Use `pytest-asyncio` (or `anyio`'s plugin) and mark tests
`@pytest.mark.asyncio` (or set `asyncio_mode = "auto"`).

## Running

`uv run pytest -q`; `-x` to stop at first failure, `-k name` to filter,
`--lf` to rerun last failures. Aim to test behaviour, not coverage numbers.

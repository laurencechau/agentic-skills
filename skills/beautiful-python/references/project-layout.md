# Project layout and tooling

The standard stack: **uv** (environments, dependencies, running), **ruff**
(lint + format), **pyright** (type checking), **pytest** (tests). In an
existing project that uses something else (poetry, black, mypy), follow it.

## Starting a project

```bash
uv init --package myapp        # src layout with a package and entry point
cd myapp
uv add httpx                   # runtime dependency
uv add --dev ruff pyright pytest
uv run myapp
```

For a one-off script, use inline script metadata instead of a project:

```python
# /// script
# requires-python = ">=3.14"
# dependencies = ["httpx"]
# ///
```

and run it with `uv run script.py`.

## Layout

```
myapp/
├── pyproject.toml
├── uv.lock               # commit this
├── README.md
├── src/myapp/
│   ├── __init__.py       # keep small: version, public re-exports
│   ├── __main__.py       # enables `python -m myapp`
│   ├── cli.py
│   └── core.py
└── tests/
    └── test_core.py
```

- `src/` layout prevents tests from accidentally importing the working tree
  instead of the installed package.
- Organize modules by domain (`billing.py`, `users.py`), not by kind
  (`utils.py`, `helpers.py`, `models.py` grab-bags).
- No import-time side effects (network calls, reading config, logging setup)
  in library modules; do that in `main()`.
- Avoid circular imports by keeping dependencies flowing one way.
- Mark the package typed with an empty `src/myapp/py.typed`.

## pyproject.toml

```toml
[project]
name = "myapp"
version = "0.1.0"
requires-python = ">=3.14"
dependencies = ["httpx>=0.27"]

[project.scripts]
myapp = "myapp.cli:main"

[dependency-groups]
dev = ["pyright", "pytest", "ruff"]

[build-system]                 # keep whatever `uv init --package` generated
requires = ["uv_build"]
build-backend = "uv_build"

[tool.ruff]
line-length = 88
target-version = "py314"

[tool.ruff.lint]
select = [
  "E", "W", "F",   # pycodestyle, pyflakes
  "I",             # isort
  "UP",            # pyupgrade: modern syntax
  "B",             # bugbear: likely bugs (mutable defaults, etc.)
  "SIM",           # simplifications
  "C4",            # comprehensions
  "PTH",           # prefer pathlib
  "RUF",           # ruff-specific
  "N",             # naming
  "BLE",           # blind except
  "DTZ",           # naive datetimes
  "LOG", "G",      # logging
  "PT",            # pytest style
  "A",             # shadowing built-ins
  "ASYNC",         # blocking calls in async code, etc.
  "S",             # security (bandit)
]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101"]   # assert is fine in tests

[tool.pyright]
include = ["src", "tests"]
pythonVersion = "3.14"
typeCheckingMode = "standard"

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = ["-ra", "--strict-markers"]
```

## The check loop

```bash
uv run ruff format .
uv run ruff check --fix .
uv run pyright
uv run pytest -q
```

Run these before declaring work done when the tools are available. Fix
findings instead of silencing them; any `noqa` / `type: ignore` names the
specific rule.

## Configuration and secrets

- Read config from env vars / files in one place at startup into a typed
  object (dataclass or pydantic-settings), then pass it down.
- Never hardcode secrets; never commit `.env`.

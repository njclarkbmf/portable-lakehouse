# Contributing

Thank you for contributing to `portable-lakehouse`.

## Development Setup

```bash
git clone https://github.com/acme-data/portable-lakehouse.git
cd portable-lakehouse
python3 -m venv .venv
source .venv/bin/activate
make install
pre-commit install
```

## Pre-Commit Checks

All pull requests must pass:

```bash
pre-commit run --all-files
make lint
make test
```

## Branch Naming

Use descriptive branch prefixes:

- `feat/<short-description>` — new capabilities or models
- `fix/<short-description>` — bug fixes
- `docs/<short-description>` — documentation improvements
- `chore/<short-description>` — CI, tooling, or dependency maintenance

## Test Requirements

- Unit and integration tests must run cleanly without external services using temporary DuckLake catalogs.
- Do not depend on wall-clock time or outbound network access inside tests.
- Every new dbt model must include column descriptions and at least one schema test (`not_null`, `unique`, or `accepted_values`).

## Pull Request Checklist

- [ ] Code follows repository conventions (type hints, docstrings, `logging` over `print`, no bare `except`).
- [ ] All tests pass with `pytest -q`.
- [ ] `ruff check`, `ruff format --check`, and `mypy src` pass.
- [ ] Documentation and `CHANGELOG.md` are updated where appropriate.
- [ ] No secrets, `.env` files, or local DuckDB/DuckLake artifacts are committed.
- [ ] Internal markdown links resolve cleanly.

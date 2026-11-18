# Backend HTTP and worker tests

From `services/api`, point `AIGNITE_TEST_DATABASE_URL` at a disposable
PostgreSQL database where the test role can create and drop its own schemas.

```sh
uv sync --locked
uv run --locked python -m pytest -q
uv run --locked ruff check main.py p03 p04 tests
uv run --locked ruff format --check main.py p03 p04 tests
```

Tests create separate schemas and temporary upload directories, start a
loopback Uvicorn server, and use a separate worker process for ordinary
processing and restart. Some cases also control leases directly to exercise
expiry, fencing, retry exhaustion, and out-of-order completion. HTTP results
are checked against OpenAPI 0.1.0 response schemas. The integration tests
skip when the test database variable is unset.

P04 coverage includes full-text and typo-tolerant retrieval, exact Unicode
citations, supersession, access revocation during answering, abstention, and
backfilling chunks created on the P03 schema. Install the PostgreSQL
`pg_trgm` extension in `public` or grant the test role permission to install it.

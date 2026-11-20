# Backend HTTP and worker tests

From `services/api`, point `AIGNITE_TEST_DATABASE_URL` at a disposable
PostgreSQL database where the test role can create and drop its own schemas.

```sh
uv sync --locked
uv run --locked python -m pytest -q
uv run --locked ruff check .
uv run --locked ruff format --check .
```

Tests create separate schemas and temporary upload directories, start a
loopback Uvicorn server, and use a separate worker process for ordinary
processing and restart. Some cases also control leases directly to exercise
expiry, fencing, retry exhaustion, and out-of-order completion. HTTP results
are checked against OpenAPI 0.1.0 response schemas. The integration tests
skip when the test database variable is unset.

Install the PostgreSQL `pg_trgm` extension in `public` or grant the test role
permission to install it.

- Retrieval checks cover full-text and typo-tolerant search, exact Unicode
  citations, role scoping, the P02 G1 and G4 development regression questions,
  and abstention reasons after grants or active versions change. Synthetic
  tests also check dependency-to-maintainer joins, scoped change contrasts
  and retention follow-ups with missing and mismatched evidence.
- P10 model route checks run both modes with controlled provider selections.
  They inspect context visibility, graph expansion, grant revocation, active
  version changes during inference, invalid selections and provider failures.
  The [P10 experiment guide](../../../docs/backend/p10-model-comparison.md)
  runs the matched suite with a real local model.
- Graph checks cover backfilling assertions and exact spans, ambiguous
  aliases, cycles, version replacement, grant revocation, and rejection of
  one assertion while another still supports the same edge.
- Impact checks cover all five P02 development scenarios, evidence and
  owner visibility, effective-date bounds, and traversal limits.
- Findings checks cover the P02 development conflict/decoy cases, explicit
  freshness dates, active evidence filtering, pagination, read-only review
  denial, serialized concurrent reviews, and audit visibility after review.
- Lifecycle checks cover immediate tombstoning across citations, search,
  graph, findings and reviews; identical hidden/missing deletion responses;
  initiator-only cleanup-job polling; retry after cleanup failure; and keeping
  content-addressed blobs used by other documents.

The P09a branch passed all 32 tests against disposable PostgreSQL 18.7 with
`pg_trgm` installed. Re-run the full suite against disposable PostgreSQL for
subsequent backend changes.
The [browser acceptance guide](../../../tests/e2e/README.md) covers the
separate live G1 and P07b journeys.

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

## Vector and offline-model checks

The default suite verifies lexical-only operation without requiring pgvector
or model downloads. Vector-specific cases skip when `public.vector` is absent.
Provision pgvector and rerun migrations to exercise the full synthetic vector,
RRF, graph context, and lifecycle coverage. Model failures use controlled
adapters; they do not require optional runtime dependencies.

For real-model qualification, follow [model provisioning](../../../docs/backend/vector-search.md),
install `uv sync --locked --extra semantic`, and run from `services/api`:

```sh
export AIGNITE_TEST_MODEL_PATH=/tmp/aignite-models/minilm
export HF_HUB_OFFLINE=1
export OMP_NUM_THREADS=2
uv run --locked --extra semantic python -m pytest -q -s tests/test_local_model.py
uv run --locked --extra semantic python -m pytest -q
```

Keep `AIGNITE_TEST_DATABASE_URL` pointed at a disposable database with pgvector.
The opt-in tests verify automatic worker indexing, semantic-only matches, exact
citations, permissions, revocation, disabled mode, replacement, deletion, and
the existing 17-question development answer regression after backfilling all
55 active corpus chunks. They do not read reserved holdout expectations.

`browser_vector_smoke.py` additionally exercises the existing web UI with a
real local model: upload, semantic search, citation drawer, restricted/missing
responses, persona change and deletion. It requires Playwright and running
live web/API servers. Inherit the API database/model/storage environment and
set `AIGNITE_E2E_ENGINEERING_CREDENTIAL` and `AIGNITE_E2E_SUPPORT_CREDENTIAL`
to the synthetic credentials used by the API. Run from the repository root:

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python services/api/tests/browser_vector_smoke.py --base http://127.0.0.1:3108
```

The script starts and stops a worker using `services/api/.venv/bin/python`.
Install a matching Chromium first, as described in the browser acceptance
guide. Use disposable data because the flow uploads and deletes a document.
Screenshots and the worker log default to `/tmp/aignite-vector-browser-results`.

## Catalog snapshot pilot

Run the catalog scenarios from `services/api` with
`AIGNITE_TEST_DATABASE_URL` pointing to a disposable PostgreSQL instance.

```sh
uv run --locked python -m pytest -q tests/test_catalog.py
```

For a backend worktree that precedes contract integration, set
`AIGNITE_TEST_CONTRACT_DIR` to the approved integration worktree's
`packages/contracts` directory. The tests load the synthetic upload from the
contract and check live response schemas. They exercise API intake and a
separate worker process, exact Unicode and CRLF citations, duplicate delivery
and stale replay, unresolved references, identity collisions, conflicting
owners, atomic replacement, tombstoning and cleanup, and grant and revocation.

## Related work

From `services/api`, use the same disposable PostgreSQL setup as for the
catalog suite.

```sh
uv run --locked python -m pytest -q tests/test_related_work.py tests/test_catalog.py tests/test_graph.py tests/test_impact.py
```

The R5 tests upload the approved synthetic examples through Uvicorn and
process jobs with a separate worker. They open exact declaration spans for
all four association types, verify both API endpoints retain the declared
direction, and cover duplicates, unresolved references, pagination, masked
roots, grants, revocation, replacement, and deletion. They also verify that
the explicit catalog dependency remains traversable and that related work
adds zero paths. An upgrade test applies migration 008 to data indexed without
related-work support and checks that a second migration run preserves the
rows and existing graph.

## WebDAV connector

Use the same disposable PostgreSQL setup as the other integration tests.
The local test provider uses real loopback HTTP with independent account
permissions. The test runs the connector and worker as separate processes
and checks the OpenAPI responses through Uvicorn.

```sh
uv run --locked python -m pytest -q tests/test_webdav.py
```

The scenarios cover initial import, exact citations, repeat polls, content
replacement and reversion, a restarted connector and worker, ACL-only
updates, access uncertainty, invalid and off-origin inventory, missed
deletion, cleanup, and recreation. See the
[WebDAV operator guide](../../../docs/backend/r6-connector-pilot.md).

## Reviewed model edge proposals

Use a disposable PostgreSQL database and run from `services/api`.

```sh
uv run --locked python -m pytest -q tests/test_edge_proposals.py
```

The integration tests run the existing API and ingestion worker, use a
controlled loopback Ollama response for repeatability, and check citations,
impact, graph-assisted context, reviewer scope, same-span isolation,
replacement, revocation, deletion, leases and interrupted calls.
[Real-model operator guide](../../../docs/backend/r7-edge-proposals.md)

## Existing regression coverage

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

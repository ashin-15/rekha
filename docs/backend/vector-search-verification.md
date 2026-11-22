# VEC-05 — Hybrid retrieval verification and handoff

Verified November 21, 2026 on `theertha/api/vector-search`, based on upstream
`7901fd4`. Contract: OpenAPI **0.1.0**, with no wire-shape or web-client changes.
Lane: `backend-api`, plus explicitly user-authorized `CHANGELOG.md` updates.
No production data or database was used; all fixtures and credentials were
synthetic. No push was requested.

## Implemented behavior

- Optional migration 006 adds pgvector storage with chunk-level cascading
  cleanup; it stays pending when pgvector is absent. Existing migrations and
  evidence identifiers are preserved.
- An optional CPU dependency extra runs provisioned local MiniLM offline.
  Model fingerprints prevent mixing incompatible query/document vectors.
  Worker indexing and resumable backfill run inference outside source locks.
- RRF combines full-text, trigram, exact cosine and bounded graph evidence.
  All channels filter active authorized evidence; traversal and final citations
  recheck access. Disabling or losing semantic setup retains lexical search.
- Integrated testing found duplicate graph sentence/containing-chunk evidence
  causing false abstention. Graph votes now reuse the containing search chunk
  where available; standalone exact graph spans remain supported.

Changed paths are confined to backend code/configuration/dependencies,
migration 006, backend tests and documentation, feature prompts, and the
authorized changelog. The first four commits are `39df4ae`, `ce637e8`,
`ce56b0c`, and `dde3af2`; the final qualification commit includes this report.
Every task has its own Unreleased entry.

## Environment and commands

PostgreSQL 18.7 ran in `/tmp/aignite-vector-pg` on loopback port 55432.
pgvector 0.8.2 was built and staged under `/tmp`, with its extension enabled
only in the disposable `aignite_vectors` database. The `postgres` database
on that same instance retained lexical-only setup. Tests create isolated
schemas and delete them afterward. Python was 3.13.16; optional dependencies
were installed from the committed API lockfile, including CPU-only PyTorch.

MiniLM snapshot: `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.
Local model directory: `/tmp/aignite-models/minilm`.
Encoding/model fingerprint:
`24ec6400fdecad125dc8eac3ce5ac5bdb172825b71f3ece910dc092334eb6fa7`.
Runtime used `HF_HUB_OFFLINE=1` and `OMP_NUM_THREADS=2`.

Run backend commands from `services/api`:

```sh
AIGNITE_TEST_DATABASE_URL=postgresql://theertha@127.0.0.1:55432/aignite_vectors \
AIGNITE_TEST_MODEL_PATH=/tmp/aignite-models/minilm \
HF_HOME=/tmp/aignite-hf-cache HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 \
  .venv/bin/python -m pytest -q

AIGNITE_TEST_DATABASE_URL=postgresql://theertha@127.0.0.1:55432/postgres \
  .venv/bin/python -m pytest -q

.venv/bin/ruff check .
.venv/bin/ruff format --check .
UV_CACHE_DIR=/tmp/aignite-uv-cache uv lock --check --offline
```

Run the contract validator from the repository root:

```sh
UV_CACHE_DIR=/tmp/aignite-uv-cache uv run --isolated --no-project \
  --with openapi-spec-validator==0.7.2 --with jsonschema==4.23.0 \
  --with pyyaml==6.0.2 python packages/contracts/validate_examples.py
git diff --check
```

The unmodified web tree was copied to `/tmp/aignite-vector-browser` to install
dependencies and build without changing product-owned files. `npm ci` and
`npm run build` passed there. The initial sandboxed build could not run its
TypeScript subprocess; rerunning outside the sandbox passed compilation and
typechecking without source edits.

The browser run inherited a synthetic test environment from
`/tmp/aignite-vector-env.sh`: database search path `vector_browser`, source
storage under `/tmp`, the same offline model, synthetic API/E2E credentials,
`AIGNITE_MODE=live`, `AIGNITE_API_BASE_URL=http://127.0.0.1:8028`, and
`PLAYWRIGHT_BROWSERS_PATH=/tmp/aignite-playwright`. Playwright 1.65.2 and its
matching Chromium were installed in `/tmp`.

```sh
source /tmp/aignite-vector-env.sh
python3 .agents/skills/webapp-testing/scripts/with_server.py --timeout 120 \
  --server 'cd /home/theertha/Projects/aignite-hack/services/api && exec .venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8028' --port 8028 \
  --server 'cd /tmp/aignite-vector-browser/apps/web && exec node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3108' --port 3108 \
  -- /tmp/aignite-browser-venv/bin/python services/api/tests/browser_vector_smoke.py \
  --base http://127.0.0.1:3108
```

## Results and limits

| Final check | Outcome |
| --- | --- |
| Full API suite with pgvector and real MiniLM | 95 passed, 253.82 seconds |
| Full API suite without pgvector | 77 passed, 18 expected skips, 176.33 seconds |
| OpenAPI 0.1.0 examples | 47 passed |
| Ruff check and format check from API directory | Passed; 45 Python files formatted |
| Offline lockfile check | Passed; 69 packages resolved |
| Unmodified web production build | Passed outside sandbox |
| Real-model browser journey | Passed; no page errors |

Relative links in the affected guides were checked on disk. Proposed shared
patch snippets use destination-relative links and are fenced separately.

The live browser passed upload, automatic embedding readiness, semantic-only
search, exact citation drawer/version, persona isolation, identical hidden and
missing citation errors (excluding per-request IDs), source deletion and empty
post-deletion search. No browser page errors occurred. Screenshots and the
worker log are in `/tmp/aignite-vector-browser-results`; these are temporary
local artifacts, not committed fixtures. The first browser attempt compared
request IDs incorrectly; that test assertion was fixed before the passing run.

Real-model qualification embedded all 55 active development corpus chunks and
passed the existing 17-question exact-answer/citation regression, including its
cross-persona negative probe. The separate real-model lifecycle test passed
automatic indexing, permissions, revocation, disabled mode, replacement and
deletion. Warm semantic query samples on the small two-document corpus were
0.18–0.193 seconds. The vehicle synonym cosine similarity was approximately
0.652 versus 0.066 for the unrelated bakery passage. These are functional
checks, not corpus-wide quality or production-scale performance claims.

The default similarity threshold remains 0.35. Independent held-out evaluation,
large-workspace latency, concurrent query load, memory sizing, reranking and
approximate vector indexing remain open. The existing visible-graph snapshot
loads the demo graph before bounded expansion. Prior frozen G4 results do not
automatically qualify this new retrieval configuration.

## Ownership and next work

`python3 scripts/check_ownership.py --owner backend-api --base origin/main --worktree`
flags only `CHANGELOG.md`, the explicit user-authorized exception. Inventory
also reports pre-existing unassigned `DESIGN.md`, `neon.ts`, `package.json` and
`package-lock.json`; all four already exist in `origin/main` and were untouched.
The ownership policy/checker was not modified.

Review and apply the exact [shared documentation requests](vector-search-shared-requests.md)
through the owning integration/product lanes. Archived research remains intact.
The completed [VEC-05 kickoff](feature-prompts/VEC-05.md) records the task scope.
No next implementation feature is agreed; qualification work is listed above
for prioritization rather than assigned as an additional feature.

## Independent merge review of b73d193

The review used OpenAPI 0.1.0, PostgreSQL 18.7, pgvector 0.8.2, the locked
CPU dependencies on Python 3.12, and the pinned MiniLM snapshot above.
Both regressions reproduced through the live HTTP endpoints on the fetched
branch before the patch:

- A successful text upload containing only invisible Unicode formatting
  characters returned no MiniLM tokens. The worker deferred the entire batch,
  including a subsequent valid upload, so a synonym search returned no result.
  The patch records that chunk as processed for the current model. The chunk
  contributes no vector matches, and remaining chunks continue indexing.
- When Support lost access to the first graph edge after the snapshot, the
  next edge still expanded despite the exhausted budget. The patch enforces
  the cap for revoked edges and uses one authorization query to decide both
  the graph vote and whether traversal may continue.

Run the following from `services/api` with the locked semantic dependencies
installed. Use one disposable database with pgvector and a separate database
without it.

```sh
AIGNITE_TEST_DATABASE_URL="$VECTOR_TEST_DB" AIGNITE_TEST_MODEL_PATH="$MINILM_DIR" \
  HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 python -m pytest -q
AIGNITE_TEST_DATABASE_URL="$LEXICAL_TEST_DB" python -m pytest -q
ruff check .
ruff format --check .
uv lock --check --offline
```

The full pgvector and MiniLM suite passed 97 tests in 238.32 seconds. The
lexical-only suite passed 77 tests in 156.56 seconds with 20 expected skips.
Ruff and the offline lockfile check passed.

The live browser check ran `services/api/tests/browser_vector_smoke.py` against
the production web build and the patched API, using the same offline model
and disposable data. Upload, synonym search, exact citation, persona isolation
and deletion all passed with zero page errors. The 47 OpenAPI examples passed.

The fixes are in the `backend-api` lane on `ashin/api/vector-search-review`.
Theertha's review and inclusion of the patch are required before integrating
the candidate. Proposed Unreleased entry for the integration owner:

> VEC-05 keeps worker indexing moving when a source produces no model tokens
> and enforces graph traversal limits after access revocation.

## Inclusion checks in this checkout

The two underlying failures were reproduced with synthetic regressions before
their respective fixes. Subsequent qualification used a new disposable
PostgreSQL 18.7 instance, pgvector 0.8.2 and pg_trgm 1.6. An isolated schema
applied migrations 001–006 and confirmed `public.vector(384)` storage.
The configured database was inspected read-only: pgvector was available but
not installed, and migrations 001–005 were recorded. It was not migrated.

The locked Python 3.13.16 semantic environment loaded MiniLM snapshot
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41` offline and returned 384-dimensional
embeddings. Its model fingerprint was
`680c9538f4c0d67d618f7259f7d8966da0fb09be8d36086cd1dca1ef0e734005`;
the local provisioned file set differs from the earlier qualification above.

With `AIGNITE_TEST_DATABASE_URL` pointed at the disposable pgvector database,
`AIGNITE_TEST_MODEL_PATH` pointed at the pinned model and `HF_HUB_OFFLINE=1`,
the following commands ran from `services/api`:

```sh
.venv/bin/python -m pytest -q tests/test_local_model.py tests/test_graph_context.py
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
.venv/bin/ruff format --check .
UV_CACHE_DIR=/tmp/aignite-uv-cache uv lock --check --offline
UV_CACHE_DIR=/tmp/aignite-uv-cache uv sync --locked --extra semantic --check --offline
```

The focused real-model and graph tests passed 12 cases; the full pgvector suite
passed 99 cases. The full suite against a separate database without pgvector
passed 79 cases with 20 skips. Ruff and both locked-environment checks passed.
All 47 OpenAPI 0.1.0 examples passed. The unmodified web app built in a temporary
copy, and the live browser journey passed upload, semantic search, exact
citation, persona isolation and deletion without page errors. It used synthetic
credentials and data, the offline model and the disposable database.

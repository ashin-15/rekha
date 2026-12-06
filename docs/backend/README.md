# Backend setup and operation

Optional vector storage is described in the [migration guide](../../services/api/migrations/README.md).
Provision `public.vector` and rerun migrations to add the embedding table.
Local model configuration is listed in `services/api/.env.example`.
The worker fills missing embeddings after ingestion commits and during idle
cycles. Model failures preserve ingestion success and leave chunks retryable.
See [local model provisioning and backfill](vector-search.md). Search combines
full-text, trigram, local vector and graph rankings when semantic retrieval is ready;
otherwise it retains lexical search.

The backend implements OpenAPI 0.1.0 intake, job polling, managed document
deletion, search, cited answers, evidence lookup, entity search, graph
inspection, impact analysis, and findings and reviews. It also serves workspace
summaries, saved conversations, document inventory, and WebDAV administration.
Start the API
and worker from `services/api` with Python 3.12 or newer, uv, and PostgreSQL with the
`pg_trgm` extension available in `public`. The migration role can install
it if granted permission. Keep database files and uploads outside Git.
Configure both processes with the same
`DATABASE_URL` and private `SOURCE_STORAGE_DIR` using process environment
variables. Use an absolute storage path to share uploads across working
directories. See [environment settings](../../services/api/.env.example)
and [migration instructions](../../services/api/migrations/README.md).

Personal workspaces can opt in to cited Gemini selection and document highlights.
[API configuration, key rotation, and verification](workspace-gemini.md)

For the synthetic demo, set distinct opaque `AIGNITE_ENGINEERING_CREDENTIAL` and
`AIGNITE_SUPPORT_CREDENTIAL` values in the API environment. An unset
credential disables that persona. The API determines the principal and
workspace from the bearer token. Engineering can ingest. The importer grants
the Engineering principal access to the documents it creates. Support is
read-only and needs explicit document grants to see sources and derived
evidence. Job polling requires ownership and at least one currently granted
source. The worker runs with trusted storage and database access.

`DELETE /v1/documents/{id}` immediately tombstones a visible managed source,
clears its active version, and returns a deletion job ID. The initiator can
poll that job through `GET /v1/jobs/{id}`; its response contains only generic
counts, status, timestamps and errors. The worker then removes derived rows
and unreferenced raw content. A tombstoned source is no longer searchable,
citable, traversable, impact-bearing, or reviewable while cleanup is pending.
If cleanup fails, keep the worker running or restart it to retry. Shared raw
content remains until no source version references it.
Review audit decisions remain stored, while snapshots that cited the deleted
source are redacted during physical cleanup.

```sh
cd services/api
uv sync --locked
uv run --locked python -m p03.db
uv run --locked uvicorn main:app --host 127.0.0.1 --port 8000
```

In a second terminal with the same database and storage settings:

```sh
cd services/api
uv run --locked python -m p03.worker
```

Use `python -m p03.worker --once` through uv to claim at most one job. For a
manual smoke check, upload a synthetic UTF-8 text file and set
`AIGNITE_SMOKE_JOB_ID` to the returned job ID before polling for completion.

```sh
AIGNITE_SMOKE_FILE=$(mktemp /tmp/aignite-smoke.XXXXXX)
printf '%s\n' 'Production Checkout depends on Production Identity for tokens.' \
  > "${AIGNITE_SMOKE_FILE}"

curl -fsS http://127.0.0.1:8000/v1/ingestions \
  -H "Authorization: Bearer ${AIGNITE_ENGINEERING_CREDENTIAL}" \
  -F format=text -F source_key=synthetic-smoke -F "file=@${AIGNITE_SMOKE_FILE}"

curl -fsS "http://127.0.0.1:8000/v1/jobs/${AIGNITE_SMOKE_JOB_ID}" \
  -H "Authorization: Bearer ${AIGNITE_ENGINEERING_CREDENTIAL}"
```

For personal workspaces, set `AIGNITE_WORKSPACE_SIGNING_SECRET` in the API and
web processes to the same server-only random value. Generate it with
`openssl rand -base64 32`. The API accepts a signed, 60-second workspace
credential from the web proxy. It applies the account's own workspace and
document grants to existing OpenAPI `0.1.0` operations. No database migration
is required. Keep the API on a private listener.


## Synthetic Backstage catalog pilot

R4 imports one complete catalog and environment pair as a versioned source
under OpenAPI `0.1.0`. Apply migration 007 before starting the API and worker.
Use a disposable database for the synthetic pilot. The web workspace
can import snapshots and filter search by `catalog_import`. The
[contract guide](../../packages/contracts/README.md#r4-synthetic-backstage-catalog-snapshot)
describes the supported descriptor subset and field locations.

From the repository root, materialize the synthetic YAML example and submit
it with the Engineering credential.

```sh
AIGNITE_CATALOG_FILE=$(mktemp /tmp/aignite-catalog.XXXXXX)
python3 -c 'import json, sys; sys.stdout.write(json.load(sys.stdin)["file"])' \
  < packages/contracts/examples/0.1.0/createIngestion-request-catalog.json \
  > "${AIGNITE_CATALOG_FILE}"

curl -fsS http://127.0.0.1:8000/v1/ingestions \
  -H "Authorization: Bearer ${AIGNITE_ENGINEERING_CREDENTIAL}" \
  -F format=backstage_yaml -F "file=@${AIGNITE_CATALOG_FILE}"
```

Poll the returned job ID and query `GET /v1/entities?query=identity`. Select
`component:commerce/identity` for production impact, then open the dependency
and owner evidence IDs via `GET /v1/evidence/{id}`. Check that both point to
the same source version with distinct `locator.field_path` and bounds. The
source grant covers the entire snapshot. Support needs a grant on its document
before any catalog evidence or derived records become visible.

Reupload the same bytes to check the unchanged count. Replace the same
catalog and environment with an updated snapshot to remove omitted
descriptors. Use `DELETE /v1/documents/{id}` to delete the source identified
by the citation's `source.document_id`. The
[live backend suite](../../services/api/tests/README.md#catalog-snapshot-pilot)
covers these operations and grants with an API and worker.

## Related work

R5 adds `GET /v1/entities/{id}/related-work` under OpenAPI `0.1.0`. Stop the
workers, apply migration 008, then start the updated API and workers. The
migration indexes declarations in active catalog snapshots, Markdown, and
ticket exports. The worker indexes new source versions before activating them.

Use a canonical ID from `GET /v1/entities`. Open the returned `evidence_id`
through `GET /v1/evidence/{id}`. A visible entity can have an empty page.
Hidden and unknown roots return the same `404`. Use `next_cursor` with the
same page size until it is null. If the visible association set changes,
request a fresh first page after `422`.

See the [declaration syntax and examples](../../packages/contracts/README.md#r5-related-work)
and the [HTTP acceptance commands](../../services/api/tests/README.md#related-work).
The supporting source, requested entity, and any peer entity all require
current visibility. These associations are separate from impact traversal.

## WebDAV Markdown connector

R6 polls one read-only synthetic WebDAV collection with a dedicated inventory
account and independently scoped Engineering and Support readers. Apply
migration 009 and use the same database and private blob store as the worker.
See [provider setup, polling, and failure behavior](r6-connector-pilot.md).

## Reviewed model edge proposals

R7 adds a disabled-by-default local model worker for eligible synthetic
Markdown and text. Apply migration 010. The Findings workflow lets reviewers
open each exact support span and approve it before the proposed edge can
affect operational traversal. [Setup and worker metrics](r7-edge-proposals.md)

## Search by source origin

Send an optional `origin` to `POST /v1/search`. The accepted values are
`markdown_upload`, `text_upload`, `ticket_import`, `message_import`, and
`catalog_import`.
Omit the field to search across all origins. Explicit null and any value
outside the enum return the standard `422` response.

```sh
curl -fsS http://127.0.0.1:8000/v1/search \
  -H "Authorization: Bearer ${AIGNITE_ENGINEERING_CREDENTIAL}" \
  -H 'Content-Type: application/json' \
  --data '{"query":"ordering checkout","limit":10,"origin":"markdown_upload"}'
```

The search starts from authorized, active source versions of the selected
origin. Full-text, trigram, and vector scoring and graph expansion all use
that scope before applying their limits. Search rechecks the origin, active
version, and grant before returning evidence. Citations retain their exact
version IDs.

For the R3 HTTP conformance checks, run from `services/api` with
`AIGNITE_TEST_DATABASE_URL` set to a disposable PostgreSQL instance. Provision
`pg_trgm` and `vector` in `public` to cover all ranking paths. The vector and
graph tests use deterministic embeddings with the real database extension.

```sh
uv run --locked python -m pytest -q tests/test_search_origin.py tests/test_hybrid.py tests/test_graph_context.py
```

## P10 model answering

The [P10 experiment guide](p10-model-comparison.md) covers the opt-in local
model modes, matched grading, and token and latency measurement on the
synthetic corpus. The [qualification follow-up](p10-model-qualification.md)
records development-only work. The [G1 regression follow-up](p10-g1-regression.md)
covers ownership and cutover proof selection. Ordinary startup uses extractive
answering.

For an experimental Groq-backed answerer, set the following in the API
process environment. Obtain the key from Groq and keep it outside Git:

```sh
export AIGNITE_EXPERIMENT_ANSWER_MODE=retrieval-only
export AIGNITE_EXPERIMENT_MODEL_PROVIDER=groq
export GROQ_API_KEY='replace-with-your-key'
# Optional: defaults to openai/gpt-oss-120b.
export AIGNITE_EXPERIMENT_GROQ_MODEL=openai/gpt-oss-120b
```

Use `graph-assisted` for the other experimental mode. This sends the question
and authorized source excerpts to Groq over HTTPS, so enable it only for data
approved for that service. The selected model must support Groq strict JSON
schema output and low reasoning effort. Provider failures return 503; invalid
selections abstain. The Groq candidate has not yet passed the project's G4 or
G1 evaluations. Unsetting the answer mode restores extractive answering;
omitting the provider with an enabled mode retains the local Ollama behavior.

## Inspect graph and impact evidence

After ingestion succeeds, find the upstream entity ID using the Engineering
credential. The API uses opaque IDs. Copy the entity ID from the response
into `AIGNITE_SMOKE_ENTITY_ID`.

```sh
curl -fsS --get http://127.0.0.1:8000/v1/entities \
  -H "Authorization: Bearer ${AIGNITE_ENGINEERING_CREDENTIAL}" \
  --data-urlencode 'query=Production Identity'

curl -fsS "http://127.0.0.1:8000/v1/entities/${AIGNITE_SMOKE_ENTITY_ID}/graph?depth=1" \
  -H "Authorization: Bearer ${AIGNITE_ENGINEERING_CREDENTIAL}"

curl -fsS http://127.0.0.1:8000/v1/impact-analyses \
  -H "Authorization: Bearer ${AIGNITE_ENGINEERING_CREDENTIAL}" \
  -H 'Content-Type: application/json' \
  --data @- <<EOF
{
  "root_entity_id": "${AIGNITE_SMOKE_ENTITY_ID}",
  "change": "Rotate tokens",
  "environment": "production",
  "as_of": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
EOF
```

The synthetic impact path goes from Production Identity to Production
Checkout. Its edge is stored in dependency direction, from Checkout to
Identity. Retrieve each returned evidence ID with `GET /v1/evidence/{id}`
under the same session. Graph and impact results depend on current grants and
active source versions. Impact follows accepted dependencies effective at
the requested instant. The local graph extractor uses a limited grammar,
and the analysis describes possible impact from available evidence.

## Findings and reviews

`GET /v1/issues` returns currently visible conflict candidates, explicit
review-date and supersession findings, ownership gaps, and proposed graph
edges awaiting review. Conflict candidates require the same parsed subject, property, and
environment, different values, and overlapping effective intervals. The
current claim parser recognizes a small deterministic set of sentence forms
used by the synthetic corpus; it does not claim to detect arbitrary
contradictions. Every finding includes active evidence IDs, and both sides
of a conflict must be visible to the caller.

Only the Engineering demo principal can review findings. `POST
/v1/issues/{id}/reviews` records the server-derived reviewer, decision,
reason, and timestamp. An edge review changes its supporting assertions in
the same database transaction as the audit record. A later source change
does not erase the review record, while findings disappear from a session
when their required evidence is no longer visible or active. Issue list
cursors are opaque and bound to the session, filters, and visible issue set.

## Persistence and recovery

- Intake accepts Markdown, plain text, and version-1 ticket/message JSON.
  The file limit is 2 MiB and an export may contain up to 50 records. Partial
  exports return generic row errors by input index.
- PostgreSQL stores workspace-scoped source identities, immutable versions,
  grants, ingestion jobs, and exact character and line spans. The content
  key is SHA-256 over original file bytes or canonical JSON for an export
  record. LF normalization applies to canonical text. Repeated content
  reuses its version, including historical content. That retry leaves the
  active version as-is.
- Raw blobs use a private content-addressed directory. Writes are atomic and
  durable before the queue transaction commits. A crash or SQL rollback
  between writing a blob and committing a job may leave an unreferenced
  blob. Preserve referenced blobs and back up PostgreSQL with the volume.
  Upload writes and cleanup use content-hash advisory locks so a concurrent
  reimport cannot lose its blob. Orphan collection beyond document deletion
  remains pending.
- A worker claims a job for 30 seconds with a unique lease token, renews
  around each source, and resumes pending items after lease expiry. A stale
  worker cannot write after reclamation. After three claims, an expired job
  fails its remaining items. A retry of its upload reuses already indexed
  versions. Chunk insertion, activation, and the per-source result commit
  together. Failed replacements preserve the previous active version, and
  an older job finishing late cannot displace a newer active version. The
  WebDAV connector clears the active version while a replacement indexes.
- Keyword search, extractive answers, and graph citations share active
  evidence resolution. The [retrieval guide](../../services/api/retrieval.md)
  describes the local baseline and its limits.

The [backend test guide](../../services/api/tests/README.md) covers the HTTP,
worker, access-control and source-lifecycle paths.

## Opt-in focused lexical search

Set `AIGNITE_EXPERIMENT_SEARCH_FOCUS=1` on the API to prioritize the topic
after a colon and space in a context-prefixed search. A query without that
separator uses the existing ranking. Results still draw from the full query,
and the API checks access to the active version before ranking and citation
resolution. The flag affects `POST /v1/search`. Answer ranking uses its
existing configuration. Keep semantic retrieval disabled when reproducing
the qualified lexical configuration.

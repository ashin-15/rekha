# VEC-02 — Local embedding lifecycle

Status: VEC-02 completed in ce637e8; historical kickoff retained for context.

Use lane `backend-api` on `theertha/api/vector-search`. Inspect Git status,
fetch and compare with `origin/main`, and preserve existing work. Writable:
`services/api/**`, `docs/backend/**`, and `CHANGELOG.md` (explicit user exception).
All other paths are read-only. Commit completed verified tasks as requested;
do not push. Follow ownership rules for cross-scope requests.

Prerequisites: VEC-01 migration 006 and semantic settings, contract 0.1.0.
Read config, worker, migration guide, deletion flow, and backend tests.
Storage is optional and migration 006 remains pending without `public.vector`.
Storage/configuration alone do not activate semantic retrieval.

Implement a local MiniLM adapter, optional dependency extra, model fingerprint,
bounded embedding batches, worker indexing, resumable backfill and retries.
Never download models at runtime. Run inference outside source locks. Missing
model must preserve ingestion success. Index active searchable chunks and
recheck source state before writing derived rows. Verify model changes,
backfill retries, replacement/deletion races and cleanup.

Commands from `services/api`: `.venv/bin/python -m pytest -q`,
`.venv/bin/ruff check .`, `.venv/bin/ruff format --check .`.
Set `AIGNITE_TEST_DATABASE_URL` to a disposable PostgreSQL database; exercise
both with and without pgvector. VEC-01 passed 19 migration/config/retrieval
tests without pgvector; additional storage tests cover dimensions and cascade.
Prepare VEC-03 kickoff and update changelog before committing.

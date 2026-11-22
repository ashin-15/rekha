# VEC-03 — Permission-scoped hybrid retrieval

Status: VEC-03 completed in ce56b0c; historical kickoff retained for context.

Task lane: `backend-api`. Writable: `services/api/**`, `docs/backend/**`, plus
the user-authorized `CHANGELOG.md`. All other files are read-only. Inspect Git
status, fetch and compare `origin/main`, preserve existing work. Commit each
completed verified task as requested; do not push.

Prerequisites: VEC-01 storage/config and VEC-02 local adapter/backfill, API
contract 0.1.0. Read `p04/evidence.py`, `p04/embeddings.py`, `p04/backfill.py`,
worker, backend setup and tests. Synthetic embedding, ingestion and lifecycle
tests passed 18 cases; real MiniLM qualification belongs to integrated testing.

Add query embeddings, authorized exact cosine retrieval and RRF across lexical,
trigram and vector ranks. Preserve existing ranking when semantic is disabled
or unavailable. Filter before scoring and recheck before returning citations.
Do not change public API shapes. Validate semantic-only matches, model mismatch,
disabled/unavailable storage/model, revocation, replacement, deletion and stable
ties. Run pytest with a disposable pgvector DB, ruff check and format checks.
Prepare VEC-04 kickoff and update changelog before committing. Shared/product
changes require their owners. No cross-scope code change is currently required.

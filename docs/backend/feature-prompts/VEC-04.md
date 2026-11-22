# VEC-04 — Bounded graph context for hybrid search

Status: VEC-04 completed in dde3af2; historical kickoff retained for context.

Lane `backend-api`; write only `services/api/**`, `docs/backend/**`, and the
explicitly authorized `CHANGELOG.md`. Read other paths. Inspect Git status,
fetch/compare `origin/main`, preserve changes. Commit completed verified tasks;
do not push. Contract stays 0.1.0.

VEC-01 through VEC-03 provide optional storage, offline MiniLM indexing,
backfill and full-text/trigram/vector RRF. Synthetic verification: 18 embedding,
ingestion and lifecycle tests; 22 hybrid/retrieval cases. Read evidence/fusion,
existing graph snapshot and model-question graph context helpers. Preserve
legacy lexical behavior when semantic retrieval is disabled or unavailable.

Add bounded graph evidence ranking from query-relevant visible entities and
retrieved evidence. Keep environments separate, exclude rejected/expired
assertions, authorize before traversal, and recheck final evidence. Fuse graph
rank with the existing three channels. Test hidden aliases and edges, cycles,
scope, unrelated expansion, replacement and revocation. Run targeted and full
API pytest against disposable pgvector, ruff check and format checks. Prepare
VEC-05 prompt; update docs and changelog before commit. No cross-scope change
is currently required; request any shared/product edits through their owners.

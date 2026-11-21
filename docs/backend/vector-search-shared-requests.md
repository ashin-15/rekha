# Vector retrieval — shared documentation requests

VEC-01–VEC-05 use `backend-api`; only `CHANGELOG.md` has an explicit user
exception. These remaining shared edits are proposed for Ashin's separately
approved integration task under the shared change procedure. Contract remains
0.1.0; no client regeneration, payload changes or consumer migration is needed.

## Exact paths and proposed wording

- `README.md`: after the live-demo setup paragraph, add:
  ```md
  For local semantic search, provision pgvector and the local MiniLM model,
  then follow [vector setup](docs/backend/vector-search.md). Hybrid retrieval
  fuses full-text, trigram, semantic and authorized graph evidence. The
  application keeps lexical search available when semantic setup is disabled
  or unavailable. No external embedding service is required.
  ```
- `docs/ARCHITECTURE.md`: replace data-flow item 2 with:
  ```md
  Retrieval filters active authorized evidence before full-text, trigram and
  exact pgvector cosine scoring. A locally provisioned MiniLM model embeds
  documents and queries. RRF combines these ranks with bounded, authorized
  graph evidence; final citations recheck current grants and active versions.
  Missing semantic setup preserves lexical ranking. The local extractive
  answerer validates exact support and abstains when evidence is insufficient.
  ```
  Replace its final vector-design-options sentence with:
  ```md
  Local vector retrieval is implemented through optional pgvector and CPU
  MiniLM. External generation remains optional. See
  [vector setup](backend/vector-search.md) and
  [verification](backend/vector-search-verification.md) for deployment and limits.
  ```
- `docs/DECISIONS.md`: replace “PostgreSQL version and pgvector plan” in the open
  questions with “production PostgreSQL hosting and resource sizing”; add:
  ```md
  VEC-01–VEC-05 use optional pgvector with local all-MiniLM-L6-v2, exact cosine
  search and RRF across keyword, trigram, vector and graph channels. Separate
  reranking and approximate indexing await corpus evaluation. The public
  contract remains 0.1.0; lexical-only deployment remains supported.
  ```
- `docs/BACKLOG.md`: add a completed VEC-01–VEC-05 backend entry:
  ```md
  Optional pgvector storage, local model indexing/backfill, permission-scoped
  hybrid RRF and bounded graph context are implemented. Verification and
  remaining quality/scale limits are recorded in
  [the backend report](backend/vector-search-verification.md).
  ```
- `docs/ROADMAP.md`: append to current status:
  ```md
  The vector-search branch implements local semantic and graph-assisted
  hybrid retrieval under contract 0.1.0. See
  [the backend qualification](backend/vector-search-verification.md).
  This branch's checks do not replace prior frozen G4 results; independent
  holdout quality and production-scale latency remain open.
  ```

Product-owned `tests/e2e/README.md` should link the backend-owned
`services/api/tests/browser_vector_smoke.py` and its setup in
`services/api/tests/README.md`. Archived research stays unchanged.

Verification: review wording against the final report, resolve all relative
links, and run the same OpenAPI validator. The backend report holds exact
commands/outcomes. No shared infrastructure or root dependency change is needed.

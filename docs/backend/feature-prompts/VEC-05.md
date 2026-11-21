# VEC-05 — Integrated hybrid retrieval qualification

Status: VEC-05 qualification completed on the vector-search branch; see ../vector-search-verification.md. No next implementation feature is agreed.

Lane `backend-api`. Writable: `services/api/**`, `docs/backend/**`, and user-
authorized `CHANGELOG.md`. Read all other paths. Inspect Git status, fetch and
compare `origin/main`, preserve existing changes. Commit completed verified
tasks when ready, as explicitly requested; do not push. Contract: 0.1.0.

VEC-01 through VEC-04 provide optional pgvector, local CPU MiniLM indexing and
backfill, RRF across lexical/trigram/vector/graph ranks, and citation checks.
Read backend/vector-search.md, retrieval.md, worker, and new embedding/hybrid/
graph-context tests. Synthetic targeted suites passed; actual offline MiniLM
produced 384 dimensions and separated a vehicle synonym from a bakery decoy.

Run the complete backend suite with a disposable pgvector database and again
without pgvector, plus ruff and contract validation. Add and run an opt-in
real-model HTTP scenario for automatic indexing, semantic-only search, exact
citations, role isolation, revocation, replacement, deletion, and disabled mode.
Reproduce the browser search/citation flow if prerequisites are available.
Measure representative warm query latency without claiming a corpus-wide
quality benchmark. Verify setup commands and documentation links, and report
commands/results precisely. Update relevant in-scope docs and changelog.
Prepare exact shared-document requests for README/roadmap/backlog owners.
No next feature after VEC-05 is agreed; record that at handoff rather than
inventing an implementation assignment. Reranker/approximate indexing are deferred.

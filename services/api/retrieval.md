# P04 retrieval and cited answers

Apply [migration 002](migrations/README.md) before starting the API and
worker. Import sources through P03, then poll the ingestion job until it
succeeds.

- `POST /v1/search` takes `{"query": "...", "limit": 10}` and returns ranked
  chunks. It combines PostgreSQL English full-text ranking and character
  trigram similarity using reciprocal rank fusion. Both signals score only
  active chunks granted to the caller in the caller's workspace. The API
  rechecks those grants before building the response.
- `POST /v1/questions` takes `{"question": "..."}`. The local extractive
  answerer selects verbatim excerpts for direct questions and independently
  supported clauses, then re-resolves each citation and verifies the claim
  text verbatim before returning it. Unsupported questions return
  `insufficient_evidence` with the same wording regardless of access scope.
- `GET /v1/evidence/{id}` returns the active version's exact chunk, original
  content hash, and Unicode offsets in LF-normalized text. Missing, revoked,
  and superseded IDs return the same error shape.

This implementation uses built-in full text and `pg_trgm` for retrieval.
Learned embeddings, pgvector, and a structured-output model remain open
provider and deployment decisions. The local answerer abstains on causal
inference and paraphrases it cannot verify. The two retrieval signals scan
authorized chunks and fuse up to 40 ranks each, which targets the demo
corpus. Large-workspace latency has not been measured.

For synthetic development seeding, load the P02 source files through the
API. Import each JSON export once and upload superseded versions before
their replacements. In the disposable database, map the active manifest's
Support-visible `(family, source_key)` records to IDs in `documents` and
insert `(document_id, 'support')` into `document_grants`. Markdown and text
use family `file`. Export rows use `ticket` or `message`. Engineering gets
the document grant when it first imports a source.

## Development smoke result

The ten P02 development smoke questions ran through the live HTTP API
against the synthetic corpus and its Engineering and Support grants.
All six direct answers matched the expected passage and source hash. Both
expected abstentions matched. The answerer also abstained on the two
cross-source questions. All six displayed citations resolved to identical
evidence. The status match was 8 of 10. The browser G1 gate remains open.

# Architecture

Next.js and TypeScript render intake, answers, evidence, graph, impact and
review views. FastAPI and Pydantic own authorization and domain logic.
Theertha leads backend implementation under Ashin's review and handoff
authority. A separate Python worker claims leased jobs from PostgreSQL. PostgreSQL stores
full-text indexes, exact pgvector embeddings, document ACLs and relational
edge assertions with evidence. A local private volume holds raw bytes. One
embedding model and one structured-output LLM sit behind backend adapters.
The frontend can proxy session concerns. Graph databases, dedicated queue
services and hosted storage are deferred.

## Data flow and invariants

1. Establish session identity on the server, validate format/size, and hash
   the upload. Create an immutable document version and durable job.
2. Preserve byte provenance and stable source locators. Extract, chunk,
   embed and validate claims and typed relationships against exact spans.
   Idempotency uses stable source identity plus content hash. Renew job
   leases and bound retries. Activate a fully indexed version atomically.
3. Filter active authorized evidence before lexical and exact vector search.
   Fuse ranks, deduplicate chunks and optionally expand one permitted graph
   hop. Validate returned claims and citation IDs against allowed evidence;
   abstain when scope or support is insufficient. Treat documents as data,
   and keep model outputs away from unrestricted SQL and tools.
4. Traverse incoming `depends_on` edges from the changed entity. Attach
   ownership and documentation relations as explanation. Proposed caps are
   depth 3, 100 nodes and 10 representative paths, with cycle detection,
   timeout and truncation metadata. A missing path means none was found
   within the visible corpus and limits.
5. Compare claim values within matching subject, property, environment and
   overlapping validity periods. Report the rules for review-due findings and
   retain human decisions. Process ACL changes even on unchanged content.
   Tombstone deleted sources before cleanup and invalidate affected caches,
   graph assertions and answer evidence on change.

## Contract to freeze in P01

[OpenAPI placeholder](../packages/contracts/openapi.yaml) currently has no
operations. This list follows the architecture report and describes planned
behavior. Final request/response examples are a P01 deliverable.

| Operation | Contract intent |
| --- | --- |
| `POST /v1/ingestions` | Validated upload/export, 202, job ID and any rejected sources |
| `GET /v1/jobs/{id}` | Queued/running/succeeded/partial-failure/failed, counts and errors |
| `POST /v1/search` | Ranked snippets with stable source-version locators |
| `POST /v1/questions` | Claims, citation references, abstention reason and timing |
| `GET /v1/entities` | Authorized entity search |
| `GET /v1/entities/{id}/graph` | Authorized bounded neighborhood and supporting evidence |
| `POST /v1/impact-analyses` | Context, possible impacts, paths, evidence and limits |
| `GET /v1/issues` | Candidate findings with scope, dates, evidence and review state |
| `POST /v1/issues/{id}/reviews` | Human review decision and auditable reason |
| `GET /v1/evidence/{id}` | Authorized versioned passage and locator |
| `DELETE /v1/documents/{id}` | Authorized tombstone and cleanup job |

Use opaque stable IDs, UTC ISO-8601 timestamps, cursor pagination and errors
shaped as `{code, message, request_id, details}`. Server identity determines
workspace and effective permissions. Agree on persona mechanism, payloads,
statuses and caps before implementation.

- Document/version holds source ID, immutable version ID, origin, timestamps,
  hash, status and access-policy linkage.
- Evidence holds version/chunk ID, exact quote and page/line/character locator.
- Entities carry typed identity and aliases. Edges are typed directed assertions
  with evidence, scope, effective dates and review status. P01 starts from the
  architecture vocabulary and freezes exact enums.
- Claims/issues retain subject/property/value, applicability and paired
  evidence where appropriate. Impact results carry explicit path edges,
  evidence, bounds, uncertainty and source-backed owners.

See the [architecture research](research/03-architecture.md) for the provisional
schema and [decisions](DECISIONS.md) for unresolved design choices.

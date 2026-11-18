# Architecture

Next.js and TypeScript render source intake, search, cited answers, evidence,
and impact paths. The browser sends its demo session credential to a
same-origin route that forwards allowlisted operations to FastAPI. The API
maps the credential to a server-defined principal and checks source grants.

FastAPI and Pydantic handle authorization and domain logic. A separate
Python worker claims leased ingestion jobs from PostgreSQL. PostgreSQL
stores source versions, grants, full-text indexes, and relational dependency
assertions. Raw bytes live in a private, content-addressed directory. The
[backend setup](backend/README.md) explains runtime configuration and migrations.

## Data flow and invariants

1. Intake validates a multipart file and returns a durable job ID. A
   stable source key and content hash identify repeat uploads. The worker
   preserves exact line and character locations, renews job leases, bounds
   retries, and activates an indexed version atomically.
2. Retrieval filters for active, authorized evidence before scoring with
   PostgreSQL full-text and trigram search. The local extractive answerer
   cites allowed evidence and abstains when support is insufficient.
   [Retrieval behavior and limits](../services/api/retrieval.md)
3. The graph extractor uses a deterministic grammar to create typed
   assertions backed by exact source spans. Entities and aliases reflect
   the evidence visible to the caller.
4. Impact analysis follows accepted incoming `depends_on` edges from the
   changed entity. If A depends on B, the stored edge goes from A to B and
   the impact path goes from B to A. The result includes cycle-safe paths,
   supporting evidence, visible owners, and cutoff reasons. The contract
   caps traversal at three hops, 100 nodes, and 10 paths. An empty result
   records that no path was found within the visible corpus and limits.

## OpenAPI 0.1.0 implementation status

The [approved contract](../packages/contracts/openapi.yaml) defines the
operations below. The [versioned examples](../packages/contracts/README.md)
describe their expected payloads. The [roadmap](ROADMAP.md) tracks remaining
verification.

| Operation | Status on main |
| --- | --- |
| `POST /v1/ingestions` | Implemented. Validates Markdown/text uploads and ticket/message JSON exports. |
| `GET /v1/jobs/{id}` | Implemented. Returns ingestion state, counts, and safe row errors. |
| `POST /v1/search` | Implemented. Returns ranked snippets with versioned citations. |
| `POST /v1/questions` | Implemented. Returns cited extractive answers or scoped abstentions. |
| `GET /v1/entities` | Implemented. Searches visible entities and aliases. |
| `GET /v1/entities/{id}/graph` | Implemented in the API. Returns a bounded neighborhood with supporting evidence. |
| `POST /v1/impact-analyses` | Implemented in the API and web workspace. Returns possible impact paths and limits. |
| `GET /v1/evidence/{id}` | Implemented. Returns an authorized exact-version passage and location. |
| `GET /v1/issues` | Planned for P08a. Returns scoped conflict and freshness findings. |
| `POST /v1/issues/{id}/reviews` | Planned for P08a. Records a human review decision. |
| `DELETE /v1/documents/{id}` | Planned. Tombstones the document and schedules physical cleanup. |

Active-version and grant checks govern citation and graph visibility.
The contract uses opaque IDs, UTC timestamps, and safe errors shaped as
`{code, message, request_id, details}`.

Provider-backed generation and vector retrieval remain design options.
See [decisions](DECISIONS.md) for open choices and the
[architecture research](research/03-architecture.md) for the original proposal.

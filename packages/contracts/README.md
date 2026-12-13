# Shared API contract

[OpenAPI 3.1](openapi.yaml) defines the approved P01 contract,
`info.version: 0.1.0`. See the [P01 decisions](../../docs/DECISIONS.md#p01-contract-review)
for the approval state. Use the approved version for generated web types,
labeled mocks and API conformance checks. Each example under
[`examples/0.1.0/`](examples/0.1.0/) is synthetic. These payloads describe
expected behavior and contain no live test results, credentials or measurements.

## Read the examples

- **Intake and job status.** Materialize the JSON request examples as multipart
  parts. Encode `file` as UTF-8, send a filename with the appropriate extension,
  and send `format` and (for a single file) `source_key` as form fields.
  `export-file-valid.json` is a standalone example of the file format.
  The export request example intentionally repeats a record key so its second
  row is rejected while the first is processed.
- **Retrieval.** Follow `searchSources-response-ok.json` or
  `answerQuestion-response-answered.json` to
  `getEvidence-response-ordering.json`. Pair `answerQuestion-request-unsupported.json`
  with the abstention. Empty search results use the same shape for absent and
  inaccessible matches.
- **Search by origin (R3).** `searchSources-request-origin.json` restricts
  `POST /v1/search` to `markdown_upload` and pairs with the Ordering search
  response above. The optional `origin` field accepts `markdown_upload`,
  `text_upload`, `ticket_import`, or `message_import`. R4 adds `catalog_import`
  for the catalog pilot. Omit the field to search across origins. Null,
  arrays, and unknown values receive `422`.
  Apply the filter to visible active source versions before ranking or applying
  limits. Hits keep the same response shape and exact-version evidence IDs.
  This additive request field retains `info.version: 0.1.0`. Deploy API support
  before clients send `origin`, since earlier deployments reject unknown fields.
- **Impact.** Use `query=Auth%20API` for the entity example and `depth=2` for
  the neighborhood example. Analyze the production Auth API using
  `analyzeImpact-request-ok.json`. Resolve each returned edge and owner
  reference through the corresponding evidence examples. Sandbox Ordering is
  excluded from the production paths.
- **Review.** Use `kind=conflict&status=open` for the issue example. Open both
  references before sending the review. A second review of the same issue uses
  the standard `409` response.
- **Deletion and permissions.** After deleting `doc_ordering`, poll the cleanup
  job and verify that the Ordering evidence ID returns the same `404` as an
  unknown ID. Under the restricted persona, the invoice evidence and the
  conflict supported by restricted material must be absent before deletion.
  The error examples expose no source metadata.

## R4 synthetic Backstage catalog snapshot

This section defines the contract for the pilot. Backend implementation and
live verification are pending.

Send one UTF-8 YAML stream to `POST /v1/ingestions` with multipart
`format=backstage_yaml` and `file`. Omit `source_key`. The first YAML document
contains `version: '1'`, a stable workspace-local `catalog` key, and
`environment` from the existing Rekha environment enum. Follow it with zero to
50 Backstage `backstage.io/v1alpha1` descriptors. The 2 MiB intake limit
applies to the whole upload. The
[synthetic request](examples/0.1.0/createIngestion-request-catalog.json)
contains a Component, its prerequisite, a same-name decoy in another namespace,
a Group, and an API.

- One snapshot represents the complete contents of a catalog and environment
  in the current workspace. It queues as one source and uses the existing job
  response. Malformed YAML returns `400`. Invalid snapshot structure,
  unsupported descriptor kinds, or repeated canonical identities return
  `422` before queueing. Reject repeated identities even when the descriptors
  happen to agree. Conflicting owners on repeated identities never create
  competing ownership or silently select a winner. Parse inline descriptors
  only. Reject duplicate mapping keys, aliases, explicit YAML tags, merge
  keys, and external substitutions in imported fields to keep field
  locations unambiguous.
- Scope entity IDs by catalog, normalized kind, namespace, name, and Rekha
  environment. Backstage identity and references are case-insensitive. A
  descriptor without a namespace uses `default`. Resolve omitted reference
  namespaces against the declaring descriptor's namespace, and omitted
  owner kinds as Group. Require an explicit kind for dependencies. Use the
  existing Rekha kinds `system` for Component and API and `team` for Group.
  Only descriptors in the same snapshot can satisfy a reference.
- A Component's explicit `spec.dependsOn` creates a directed
  `depends_on` assertion from consumer to prerequisite. A Component or API's
  `spec.owner` pointing to a Group creates an `owned_by` assertion. Only
  resolved supported targets contribute assertions. Unresolved references,
  shared ownership, `consumesApis`, and `providesApis` contribute zero
  dependency paths. The
  [impact example](examples/0.1.0/analyzeImpact-response-catalog.json) opens
  the [dependency](examples/0.1.0/getEvidence-response-catalog-dependency.json)
  and [owner](examples/0.1.0/getEvidence-response-catalog-owner.json) in the
  same source version.
- Use `source.origin: catalog_import` for catalog evidence. For each assertion
  cite the original scalar lexeme, exact character and line bounds in the
  newline-normalized file, and the field path. For example, `/1/spec/dependsOn/0`
  points to the first dependency in YAML document one, counting the header as
  document zero. The source content hash covers the raw upload.
- Byte-identical deliveries may produce separate jobs and reuse the same
  source version. Replaying a superseded version does not reactivate it.
  A successful replacement switches the active version atomically, preserving
  the stable IDs of surviving descriptors and removing omitted descriptors
  and their relationships. A header-only replacement removes all descriptors.
  Managed document deletion tombstones the whole snapshot before physical
  cleanup. Superseded or deleted citations return the standard `404`.
- The ingesting principal receives the existing document grant. The grant
  covers the complete snapshot, including all entities and evidence derived
  from it. Creating or replacing the source does not grant another principal
  access. Revocation and deletion remove the corresponding evidence and graph
  results, including derived paths and metadata. An inaccessible ID returns
  the same response as an unknown ID.

The pilot adds an intake format, a search filter and response origin value,
and an optional locator field to OpenAPI `0.1.0`. Existing request forms
and evidence shapes remain accepted. Strict consumers may reject the new
origin value. The Rekha workspace supports catalog upload, origin filtering,
and field citations. [R4 browser acceptance](../../tests/e2e/README.md#r4-catalog-browser-acceptance)

## R5 related work

Call `GET /v1/entities/{id}/related-work` with a canonical ID from the existing
entity routes. The [populated page](examples/0.1.0/listRelatedWork-response-ok.json)
contains four association types. The
[empty page](examples/0.1.0/listRelatedWork-response-empty.json) represents a
visible entity with no visible associations. Inaccessible and unknown entity
IDs use the standard `404`.

- **Tickets and decisions.** Start the decoded `text` of a `ticket` export
  record with one or more consecutive `Related-Ticket: <entity_id>` lines.
  Start a Markdown decision file with consecutive
  `Related-Decision: <entity_id>` lines. The first declaration starts at
  character zero of the newline-normalized text. Each declaration is one
  case-sensitive line with one space before the opaque ID and no trailing
  space. The block ends at the first nonmatching line. Match existing
  canonical IDs exactly. An unresolved ID contributes no row, and parsing
  continues through the rest of the block. Names, aliases, assignments,
  and mentions in the body contribute no association. The
  [ticket](examples/0.1.0/createIngestion-request-related-ticket.json) and
  [decision](examples/0.1.0/createIngestion-request-related-decision.json)
  use the existing ingestion formats. Each row uses the active source
  title and document ID and cites the whole declaration line, excluding
  the line ending.
- **API relationships.** On a Backstage Component, a scalar list entry in
  `spec.consumesApis` or `spec.providesApis` yields `consumes_api` or
  `provides_api`. Resolve the target using the R4 snapshot scope and
  reference syntax, with default kind API and the declaring namespace.
  Only API targets in the same snapshot qualify. Malformed, ambiguous, or
  unresolved references yield no association and leave the existing R4
  intake behavior intact. Return both endpoint IDs from either endpoint's
  page and preserve the Component-to-API direction. The
  [catalog upload](examples/0.1.0/createIngestion-request-related-catalog.json)
  illustrates namespace defaults, an unresolved target, and a quoted
  reference. Cite the original scalar lexeme and its field path.

Return one row per type and pair of endpoints. When the same active source
declares the same association more than once, use its earliest exact
declaration. Require the requested entity, any peer entity, and the exact
supporting source version to be currently visible in the same workspace.
Hidden, revoked, superseded, or deleted support contributes no row, title,
ID, count, or cursor state. Sort visible rows by `type` and then
`evidence_id` in ascending ASCII order before applying `limit`. Use the
opaque `next_cursor` to fetch the next page. A change to the visible
association set invalidates its old cursors with `422`.

Open each row's `evidence_id` through `GET /v1/evidence/{id}`. The evidence
route checks current visibility again, so a citation invalidated between the
list and the evidence request returns `404`. Related-work rows stay outside
graph assertions and impact traversal. A ticket linking two systems, a
ticket assignment, a shared owner, and a Component's API relationships each
create zero operational dependency paths. Explicit `dependsOn` and
`owner` declarations keep their R4 behavior.

R5 adds a single read route to OpenAPI `0.1.0`. The existing evidence
locator accepts two additional field paths for R5 API citations. Existing
request and response shapes stay compatible. Migration 008 and the API implement this route.
The workspace lists related work on demand. Mock and live browser checks
opened all four citation types. The live journey also verified revocation,
replacement and deletion. [R5 browser acceptance](../../tests/e2e/README.md#r5-related-work-browser-acceptance)

## Validate a contract change

Run from the repository root.

```sh
uv run --isolated --no-project --with openapi-spec-validator==0.7.2 --with jsonschema==4.23.0 --with pyyaml==6.0.2 python packages/contracts/validate_examples.py
```

The validator checks OpenAPI structure, every referenced payload, version
directory coverage, and cross-example references for citations, paths,
owners and conflicts. The catalog examples also check the raw upload hash,
exact YAML field bounds, and the dependency and owner references in the impact
response. During the backend handoff, repeat the journey against a running API
and worker. Include initial upload, duplicate and stale replay, unresolved
references, collisions across identity scopes, conflicting owner rejection,
replacement and descriptor removal, whole-source deletion, and grant and
revocation probes through entity, graph, impact, search and evidence routes.

The related-work examples check all four row types, their source upload
hashes and exact citations, canonical endpoint IDs, and the empty page.
For backend acceptance, run the catalog, graph, and impact regression suites
with a disposable PostgreSQL database. In the live R5 journey, list related
work from the Component and API endpoints and open every citation. Use a
second caller to exercise hidden support, grant and revocation, and identical
responses for hidden and unknown roots. Replace and delete the supporting
sources and verify that removed rows and their old citations disappear.
Cover scoped ID collisions, unresolved targets, deterministic pagination,
and stale cursors. Compare impact paths with and without R5 declarations,
using sources that include ticket assignment, shared ownership, and
contextual links alongside an explicit dependency that still traverses.

## Workspace Gemini

The additive `0.1.0` key operations require a personal workspace session.
Authenticated workspace sessions can read deployment provider availability. Key creation accepts a write-only `AQ.` key and a paid
billing confirmation. Test and removal identify a key by its workspace-local
opaque ID. Settings responses expose metadata and status only.

Document summary requests identify the selected active version. A missing or
inaccessible document returns `404`, an outdated version returns `409`, and
unavailable Gemini returns `503`. Each highlight uses the existing exact
`Evidence` shape. An empty highlight array means the excerpts supplied no
usable selection. Question and conversation results may include
`answer_method` to identify Groq selection, Gemini selection, or local fallback. Existing
results can omit the field.

`GET /v1/ai/status` reports the configured first `answer_route` for the
authenticated workspace and `semantic_search` readiness. A configured route
does not guarantee provider availability; semantic readiness does not guarantee
indexing coverage. Question results can additionally report `rule_based`,
`ollama`, or `experimental_groq` as their answer method. Older responses may
omit the method. Consumers that exhaustively validate the prior enum must be
updated before they receive the new values.

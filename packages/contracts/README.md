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
origin value and web labels may require an update. Run the pilot through the
API and worker on disposable data. Coordinate consumer support before
exposing imported catalog data through existing web deployments.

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

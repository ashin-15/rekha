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
  response above. The optional `origin` field accepts one of `markdown_upload`,
  `text_upload`, `ticket_import`, or `message_import`. Omit it to preserve the
  existing search behavior. Null, arrays, and unknown values receive `422`.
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

## Validate a contract change

Run from the repository root.

```sh
uv run --isolated --no-project --with openapi-spec-validator==0.7.2 --with jsonschema==4.23.0 --with pyyaml==6.0.2 python packages/contracts/validate_examples.py
```

The validator checks OpenAPI structure, every referenced payload, version
directory coverage, and cross-example references for citations, paths,
owners and conflicts. The implementation tasks verify the same journey
against a running API.

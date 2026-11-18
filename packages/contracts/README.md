# Shared API contract

Contract freeze is pending (P01). [Architecture](../../docs/ARCHITECTURE.md)
lists the proposed operations and invariants. Ashin will write the agreed
`openapi.yaml` and versioned payloads under `examples/` after both developers
review a draft. The empty OpenAPI file reserves the source-of-truth path and
defines zero product operations. Consumers can begin contract-independent work
while P01 is open. After freeze, mocks and API contract tests consume the same
examples, and the web client is generated under `apps/web/src/generated/`.

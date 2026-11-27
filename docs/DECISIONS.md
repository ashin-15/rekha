# Original project decisions

This record covers setup and the P01 contract freeze. See the current
[architecture guide](ARCHITECTURE.md) for later implementation decisions.

| Decision | Reason |
| --- | --- |
| Use the research summary for reconciliation, ownership report for write scopes, architecture for endpoint names and roadmap for thresholds. | The research pack explicitly sets source precedence. |
| Make Markdown/text plus one JSON ticket/message export family core; defer PDF. | The architecture's broad text-bearing upload language could include PDFs. The canonical scope and roadmap place PDF after the first slice. |
| Use the roadmap's Auth API migration affecting ordering, invoicing and support as the working story. | Reports illustrate billing auth retirement and key rotation. Start with one coherent scenario; both developers confirm exact identifiers and planted failures in P01. |
| Begin with relational dependency assertions and reverse traversal of `depends_on`. | This fits a small corpus and avoids synchronizing permission and deletion state with a second store. Start enum discussion from architecture vocabulary; the ecosystem's relations are illustrative. |
| Ashin writes shared project docs, prompts and the archive through the integration lane. | The ownership report names scoped docs and root files but leaves the requested top-level docs and prompts unassigned. The shared lane keeps one writer and joint review. |
| Theertha leads backend work; Ashin controls backend review and can take over scoped backend tasks. | One active writer per lane preserves parallel work and lets Ashin direct or implement backend changes. |
| Preserve the research byte-for-byte under `docs/research/`. | The five originals were moved to this workspace before setup. Keeping them together preserves attribution and relative links and makes room for the project README. |
| Scaffold framework startup plus an empty OpenAPI 3.1 draft. | Runtime basics are known. Product schemas, DB and worker startup, provider SDKs and deployment are implementation decisions. Starter manifest versions are setup defaults; owners review and lock resolutions. |
| Reserve future GitHub and orchestration paths without adding a workflow. | The research discusses GitHub conditionally and the team has selected no host. No remote is needed for setup. |

## P01 contract review

**Approved** - [Aignite API 0.1.0](../packages/contracts/openapi.yaml).
Ashin approved this version on November 18, 2026, acting as project lead
in place of Theertha's sign-off for P01. The scaffold's `0.0.0` had no
product operations, so the initial contract requires no consumer migration.
Use this spec and its versioned examples once the contract lands on the
integration base. Review future schema changes with both consumers and add
a new example directory for each contract version. Breaking wire changes
require a consumer migration plan.

| Topic | Decision for 0.1.0 |
| --- | --- |
| Scenario | Production Auth retires legacy session token issuance. Ordering and Invoicing depend on Auth, and Support Console depends on Invoicing. Sandbox Ordering depends on the separate Sandbox Auth API. The development examples include two overlapping production lifetime claims. |
| Authentication | Provision two opaque demo session credentials outside the repository. The API maps each credential to a server-defined principal, workspace, grants and permissions. Engineering can read the demo corpus and manage ingestion, review and deletion. Support is read-only and can read its granted sources, including the Support playbook. Restrict the Invoice lookup passage and at least one production conflict passage to Engineering. Re-evaluate grants on each request. A browser proxy may manage the session, and never takes role or workspace from caller-supplied API payloads. P09a uses controlled fixture administration for revocation and replacement coverage. |
| Privacy | All operations authenticate. Return the same `404` for missing and inaccessible resources, and use `403` only for an action on a visible resource or a global action denial. Filter before retrieval, model context and traversal, and recheck visibility before output. Job results, totals, page cursors, and cutoff reasons reflect only visible information. |
| IDs and citations | Document IDs survive reindexing. In a workspace, source identity uses the origin family and stable source key, with export IDs scoped to the record kind. Document versions are immutable. Evidence IDs bind an exact version, chunk and span. Unicode character offsets are zero-based and end-exclusive in the canonical extracted text after newline normalization to LF. Line numbers are one-based and inclusive. Hash the original uploaded bytes, or the canonical UTF-8 JSON of an individual export record using sorted keys, compact separators and unescaped Unicode. Supersession, revocation and tombstoning invalidate active evidence immediately. |
| Intake | Use one UTF-8 multipart file per request, capped at 2 MiB, and at most 50 records in a version-1 JSON export. Treat original source URLs as display metadata. Malformed envelopes, unsupported formats or a file with no acceptable sources fail the request. A valid batch with at least one acceptable record returns an ingestion job and safe row-level rejections. An identical source/content retry reuses the version, and failed replacement indexing preserves the prior active version. |
| Jobs | Job kinds are ingestion and deletion. States are queued, running, succeeded, partial_failure and failed. Terminal success can include unchanged records. Partial failure means at least one source failed and at least one succeeded or was unchanged. Failed means no source succeeded or was reused. Deletion acknowledges an already-applied tombstone and schedules physical cleanup. The authorized initiator can poll its cleanup job without receiving deleted metadata. |
| Graph and impact | Edges are subject to object. If A depends on B, the edge is A → B and the impact path for a change to B is B → A. Traverse accepted, currently supported dependencies only. Keep production, staging and sandbox identity distinct. Reject ambiguous aliases until resolved. Return simple paths, scoped to the requested environment and effective instant, and report visible cutoff reasons for bounds. Operational impact uses dependencies only. Owners require their own evidence. |
| Findings and reviews | Conflict candidates compare two active claims with matching subject, property and environment and overlapping validity intervals. Date intervals include the start and exclude the end, with null for an open bound. Freshness reports a named rule and visible active evidence. Supersession findings cite the active replacement. Proposed edge review uses an `edge_review` issue. Accepting it enables traversal while evidence remains active. Rejecting it excludes the edge. A review records a server-derived reviewer ID, decision, reason and UTC timestamp. |
| Errors and pages | Return `code`, `message`, `request_id` and `details` for errors. Details contain safe field names and generic messages. Paginate entity and issue lists with an opaque cursor bound to the session, equivalent filters and current grants. Request timestamps use UTC with a `Z` suffix. |

## Questions recorded at setup

- Confirm provider/model IDs, token and spend caps, and the deployment
  PostgreSQL version and pgvector plan. Local PostgreSQL startup,
  migrations, and worker commands are in the [backend setup](backend/README.md).
- Confirm time available, demo scenario details, host and deployment target,
  organizer deadline, submission format and reuse rules. Switch to the
  reduced plan if available hours are close to 100 combined.

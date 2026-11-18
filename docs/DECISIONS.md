# Decisions and open questions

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

## Open before or during P01

- Confirm persona/authentication design, exact IDs, edge enums, OpenAPI payloads,
  failure and review semantics. Edge review is in the roadmap; the architecture
  defines issue reviews only. Agree on representing edge review as an issue
  before adding any public operation.
- Confirm provider/model IDs, token/spend caps, PostgreSQL/pgvector versions,
  runtime and migration tooling, and local DB/worker startup.
- Confirm time available, demo scenario details, host and deployment target,
  organizer deadline, submission format and reuse rules. Switch to the
  reduced plan if available hours are close to 100 combined.

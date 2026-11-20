# Development backlog

P01–P09b are integrated, including setup tasks P02a and P03a. G2 and G3
passed on the integrated candidate, and P10/G4 is complete. The P10 model
comparison, token measurements, and automated rehearsals are recorded in
the [G5 verification record](product/g5-verification.md). G5 still requires
independent clean boots and timed presenter rehearsals with Ashin and
Theertha. See the [P10 handoff](product/feature-prompts/P10.md).

Theertha is the default backend assignee. Ashin can assume a scoped backend
task through the [handoff](OWNERSHIP.md#backend-control-and-handoff). Use
the approved OpenAPI `0.1.0` contract for consumer work. The table records
original dependencies and acceptance criteria.

| ID | Owner and allowed paths | Dependencies | Work and acceptance |
| --- | --- | --- | --- |
| P01 | Ashin integration, `packages/contracts/**`, `docs/DECISIONS.md` | Joint design review | Freeze scenario, schemas, auth assumptions, stable IDs, errors, direction and versioned examples. Both developers approve and can validate the same examples. |
| P02a | Ashin, `fixtures/**`, `docs/product/**` | None | Draft the Auth migration story and five marked synthetic Markdown passages with source/owner labels. Sketch two expected paths and one scope decoy without relying on API fields. |
| P03a | Theertha, `services/api/**`, `docs/backend/**` | None | Start the framework shell from a clean dependency install and record the command and result. Document candidate persistence and restart invariants without adding product routes or migrations. |
| P02 | Ashin, `fixtures/**`, `docs/product/**` | P02a, P01 | Build 40–60 synthetic records, manifest and 48 gold cases. Include roles, versions, cycles, contradictory claims and decoys. Theertha reviews labels; reserve 16 holdout cases. |
| P03 | Theertha, `services/api/**`, `docs/backend/**` | P03a, P01 | Implement import adapters, leased jobs, source persistence and visible per-source errors. Test duplicate input, worker restart and unsupported format. |
| P04 | Theertha, `services/api/**` | P03 | Implement authorized hybrid retrieval and validated cited QA. Test exact-version citations, role scope and abstention. |
| P05 | Ashin, `apps/web/**`, `tests/e2e/**` | P01 for mocks, P04 for integration | Enable accessible intake, search, answers and citation inspection. Exercise loading, empty and failure states and pass G1 with the real API. |
| P06 | Theertha, `services/api/**` | P03, P02 | Extract typed edges, validate evidence spans and handle ambiguous aliases. Rejecting or superseding evidence removes unsupported edges. |
| P07a | Theertha, `services/api/**` | P06 | Return bounded reverse-dependency paths, cycle-safe traversal, supporting evidence and authorized owners. Check three changes and report cutoff. |
| P07b | Ashin, `apps/web/**`, `tests/e2e/**` | P01 for mock; P07a for real API | Show direct/indirect possible impacts and open evidence for each hop. Test all three paths and missing evidence. |
| P08a | Theertha, `services/api/**` | P03 | Generate scoped conflict candidates and version/review-due findings; persist human review. Test time and environment decoys. |
| P08b | Ashin, `apps/web/**`, `tests/e2e/**` | P01 for mock; P08a and P05 for real API | Compare both passages, show rule and scope, and verify review updates. Run G3 suite. |
| P09a | Theertha, `services/api/**` | P04, P06 | Check permissions directly across endpoints, including graph and caches. Verify revocation, replacement and deletion invalidate active evidence. |
| P09b | Ashin, `fixtures/**`, `apps/web/**`, `tests/e2e/**` | P02, P05, P09a for live checks | Exercise persona switch and changed/deleted sources. Verify visible metadata, counts and citations reveal zero restricted information. |
| P10 | Ashin, `fixtures/**`, `tests/e2e/**`, `docs/product/**`, `docs/demo/**` | P02, integrated P05/P07b/P08b/P09b | Record full/holdout denominators, measured latency/tokens, comparison and limits. Both developers verify clean boot and rehearse twice; Theertha fixes API issues through separate owned tasks. |

Integrate one small slice daily with one happy-path and one negative check.
Report what changed, what now works and what blocks the other owner.
After each completed feature, link a paste-ready kickoff prompt for the next
actionable task. Prepare or refresh it when queueing that task for an agent.
Follow the [feature handoff prompt rules](../AGENTS.md#feature-handoff-prompts)
for where to save it and what to include.
Use the [shared change procedure](OWNERSHIP.md#shared-change-procedure) when a
task needs edits outside its listed paths.

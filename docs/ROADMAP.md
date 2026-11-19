# Roadmap for November 19 to December 13, 2026

Dates are internal targets in India local time. Confirm the organizer's
deadline and format separately. Plan assumes four focused hours per person
daily, about 200 combined hours. Use the reduced scope below near 100 hours.
Task IDs refer to the [backlog](BACKLOG.md).

## Status as of November 18, 2026

Main includes work through P07b at `21b0e21` under OpenAPI `0.1.0`.
P02 provides 56 synthetic source versions and 48 gold cases, including 16
reserved holdout cases. P03–P05 deliver durable intake, scoped search, and
cited answers. P06–P07b add typed evidence graphs, bounded reverse dependency
traversal, and a browser workspace for inspecting impact paths and their
supporting evidence. See the [changelog](../CHANGELOG.md) and
[browser verification](../tests/e2e/README.md).

- Theertha implements scoped conflict and freshness findings and persists
  human reviews. [P08a kickoff](backend/feature-prompts/P08a.md)
- Ashin builds conflict comparison and review workflows using the approved
  mock examples. Live verification depends on P08a.
  [P08b kickoff](product/feature-prompts/P08b.md)

## Schedule

| Date | Ashin | Theertha | Integration exit |
| --- | --- | --- | --- |
| Nov 19 | Draft synthetic story and web workflow; write approved P01 contract | Verify API shell and propose data/identity model | Agree stable IDs, evidence, direction, errors and personas |
| Nov 20 | Build versioned mocks and source viewer; draft first records | Persist versions/chunks and source metadata | Same contract examples validate on both sides |
| Nov 21 | Intake/status UI; grow corpus | Markdown/text and JSON adapters | Both formats surface origin, version and failures |
| Nov 22 | Search UI and highlights | Hybrid search and authorization filter | Ranked evidence resolves; restricted results are absent |
| Nov 23 | Answer and citation states | Cited generation and abstention | G1 real upload-to-answer journey |
| Nov 24 | Gold source labels and baseline | Tune development retrieval | Record baseline and highest-impact failure |
| Nov 25 | Graph mock and reference edges | Validate typed edges and evidence spans | Each proposed edge has direction and exact evidence |
| Nov 26 | Graph display and evidence inspection | Resolve aliases conservatively; bound traversal | One cross-department path end to end |
| Nov 27 | Impact form and paths | Impact endpoint and cycle handling | Three expected impact paths |
| Nov 28 | Display edge review status | Retire rejected/superseded support | Review changes active graph consistently |
| Nov 29 | Compare retrieval-only with graph-assisted output | Repair evidence and extraction errors | G2 and scope cuts |
| Nov 30 | Conflict comparison | Scoped conflict rule | Both passages are inspectable |
| Dec 1 | Review-due view | Version-aware freshness rules | Age and supersession are distinct |
| Dec 2 | Show source-backed owners and uncertainty | Resolve owners from approved edges | Unknown owners remain explicit |
| Dec 3 | Review conflict and decoy cases | Reduce false positives | G3 and feature scope freeze |
| Dec 4 | Persona switch and restricted-source browser cases | Audit direct API, graph and cache ACLs | No role leaks |
| Dec 5 | Reimport/deletion workflows | Invalidation and retry checks | Active search/edges reflect lifecycle |
| Dec 6 | Accessibility, list fallback and error recovery | Timeouts, retries and quotas | Failures leave a useful recovery path |
| Dec 7 | Run held-out evaluation | Fix correctness/security blockers only | G4 release candidate; freeze schema/dependencies |
| Dec 8 | Repair evaluation/UI regressions | Repair API regressions | Rerun affected cases and smoke suite |
| Dec 9 | Setup/docs/storyboard | Verify fresh setup and seed/reset | Both people boot independently |
| Dec 10 | Rehearse timed demo and pitch | Observe traces and fix instability | G5; code freeze except blockers |
| Dec 11 | Record labeled backup | Verify demo seed, secrets config and rollback | Live and backup demo reflect the same candidate |
| Dec 12 | Prepare submission materials | Final smoke | Submission package ready |
| Dec 13 | Submit at verified deadline | Support critical issues | Preserve final version, evaluation and confirmation |

## Evaluation gates

Prepare 40–60 synthetic records across Engineering, Finance and Support;
target 15–25 entities and 25–40 labeled relationships. Define 48 evaluation
cases (32 development, 16 stratified holdout). Include 12 direct, 8 cross-source,
8 impact, 8 documentation-health (4 conflicts and 4 decoys), 6 insufficient-
evidence and 6 permission cases. Keep deterministic lifecycle and graph checks
separate. Report full-suite and holdout numerators/denominators separately.

| Gate | Planned target | Status | Failure response |
| --- | --- | --- | --- |
| G1 Nov 23 | Two formats, 10 smoke questions, all displayed citations resolve, unsupported query abstains | **Passed.** All ten live development cases matched, including both abstentions. The browser opened 10 search and 11 answer citations. | Pause graph expansion to repair |
| G2 Nov 29 | Relevant-source recall@5 ≥80%, shown edge precision ≥90%, three impact fixtures pass | **Open.** All three live browser impact cases passed and eight hop citations opened. Recall@5 and shown-edge precision remain unmeasured. | Narrow relation types and use reviewed edges; cut optional formats/connectors |
| G3 Dec 3 | Both passages per alert; ≥3/4 actual conflicts and ≤1/4 decoys flagged | Planned after P08a and P08b integrate. | Narrow rules and disclose uncertainty |
| G4 Dec 7 | Zero permission leaks in cases and direct API checks, zero broken displayed citations, ≥90% factual claim support, ≥5/6 abstentions across full suite | **Open pending integration.** The reviewed backend snapshot met the thresholds. It scored 48/48 on the original regression and 44/48 with the refreshed split, including 12/16 on holdout. The refreshed run had zero measured leaks, 0/114 broken citations, 22/22 supported claims and 6/6 strict abstentions. Rerun on the integrated revision. | Block release on leakage and fix trust failures |
| G5 Dec 10 | Two clean boots, two uninterrupted timed demo runs, latency and tokens measured on ≥20 runs with model/hardware recorded | Planned with P10 evaluation and rehearsal. | Reduce demo scope and use labeled recorded backup if needed |

Track missed edges alongside precision. Compare graph-assisted and
retrieval-only results on the same cases. Holdout is for final evaluation and
needs replacement if used for tuning. Thresholds are planned targets.
[Original roadmap and evaluation sources](research/04-roadmap.md)

For roughly 100 combined hours, reduce to 25–30 synthetic records and 24
cases, retaining every negative category. Preserve two adapters, cited answers,
one reviewed graph, three impact cases, review-date rules and narrow conflict
detection. Use a list as the graph fallback. Skip optional PDF, live connectors,
streaming and exports.

# Hackathon roadmap and verification gates

This document records the original November 19 to December 13, 2026 plan.
See the [development roadmap](product/development-roadmap.md) for subsequent
milestones and the [workspace guide](../apps/web/README.md) for current setup.

Dates are internal targets in India local time. Confirm the organizer's
deadline and format separately. Plan assumes four focused hours per person
daily, about 200 combined hours. Use the reduced scope below near 100 hours.
Task IDs refer to the [backlog](BACKLOG.md).

## Status as of November 22, 2026

Main includes work through P09b under OpenAPI `0.1.0` and the P10 evaluation
and rehearsal tooling. The live workspace supports durable intake, scoped search
and cited answers, evidence-backed impact paths, conflict and freshness
findings, human reviews, and source replacement and deletion. G1 through G4
have passed. P10 added an opt-in local model and measured the matched
retrieval-only and graph-assisted modes. The frozen rehearsal candidate
passed independent G4 trust checks and two automated boot and walkthrough
sequences. G5 passed and closed for this candidate on November 22 under
the revised sign-off criteria. See the
[P10 verification record](product/g5-verification.md).

## Workspace redesign

The local redesign adds six direct desk URLs, a collapsible workspace rail,
a responsive citation inspector, and shared Tailwind and shadcn/ui
components. The live API adds scoped workspace summaries, saved
conversations, ownership gaps, document inventory, and WebDAV
administration under OpenAPI `0.1.0`.

Apply migrations 011 through 013 before releasing the redesigned web build.
During preview, keep the prior web build available separately for comparison
and rollback. Existing clients can continue to use their current endpoints.
See the [workspace guide](../apps/web/README.md) and
[browser acceptance journeys](../tests/e2e/README.md) for local verification.

## Original schedule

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
| G2 Nov 29 | Relevant-source recall@5 ≥80%, shown edge precision ≥90%, three impact fixtures pass | **Passed and closed on `a94152d`.** Recall@5 was 29/29. Chromium passed 3/3 impact fixtures and verified 8/8 rendered hops against gold evidence. | Narrow relation types and use reviewed edges; cut optional formats/connectors |
| G3 Dec 3 | Both passages per alert; ≥3/4 actual conflicts and ≤1/4 decoys flagged | **Passed and closed on `a94152d`.** Chromium detected 4/4 actual conflicts, flagged 0/4 decoys, and opened both exact passages for all four alerts. | Narrow rules and disclose uncertainty |
| G4 Dec 7 | Zero permission leaks in cases and direct API checks, zero broken displayed citations, ≥90% factual claim support, ≥5/6 abstentions across full suite | **Passed on `cb4a51b`.** The integrated candidate scored 48/48 on the original regression and 44/48 with the refreshed split, including 12/16 on holdout. The refreshed run had zero measured permission leaks, 0/114 broken citations, 22/22 supported claims and 6/6 strict abstentions. All 35 direct masked probes passed. | Block release on leakage and fix trust failures |
| G5 Dec 10 | Two clean automated boots, two uninterrupted timed live browser walkthroughs, and latency and provider tokens measured on ≥20 model-backed runs with model and hardware recorded | **Passed and closed for the frozen P10 candidate.** Both boots and walkthroughs passed on one host. The qualified retrieval-only candidate recorded latency and provider token counts on 26 calls. The matched graph-assisted comparison is recorded. | Reduce demo scope and use labeled recorded backup if needed |

Track missed edges alongside precision. Compare graph-assisted and
retrieval-only results on the same cases. Holdout is for final evaluation and
needs replacement if used for tuning. Thresholds are planned targets.
[Original roadmap and evaluation sources](research/04-roadmap.md)

### G2 and G3 closure evidence

The November 20 run used the production web build in live mode, the API and
worker from `a94152d`, and a fresh PostgreSQL 18.7 database with `pg_trgm`.
The P05 seed imported 56 synthetic source versions and assigned 38 Support
grants. The evaluation used the development and refreshed holdout splits.

| Measurement | Full sample | Refreshed holdout |
| --- | ---: | ---: |
| Relevant source versions returned in the top five across 20 questions | 29/29 | 10/10 |
| API impact cases with all required paths and expected reachable entities | 8/8 | 3/3 |
| API impact edges matching gold direction, relation, scope, review and evidence | 12/12 | 2/2 |
| Actual conflicts detected in Chromium | 4/4 | 1/1 |
| Scoped decoys flagged in Chromium | 0/4 | 0/1 |

For G2, the browser exercised the three designated development impact cases.
Each rendered hop was matched to the labeled edge by endpoints, direction,
relation, scope and review state. Its opened citation was checked against
the supporting source hash and passage. For G3, the browser loaded every
visible conflict alert, opened both citations, and checked the displayed
pairs against all eight labeled cases. The API evaluation independently
detected 4/4 conflicts and flagged 0/4 decoys. The standard findings journey
also passed its checks for review persistence, scoped access and concurrent
review handling.

Use the [live setup and browser commands](../tests/e2e/README.md) for
`p05_seed.py`, `p07b_impact.py live`, and `p08b_findings.py live`. Before
running browser reviews that mutate the database, run
`p10_g4.py --holdout holdout-v2` using the
[evaluation commands](product/g4-evaluation.md#integrated-verification).
Sum the retrieved and relevant source counts for recall@5 and the supported
and returned edge counts for API precision. To reproduce the additional
browser grading, score the rendered P07b hops against the P02 manifest
and the P08b comparison pairs against both fixture splits before recording
reviews.

For roughly 100 combined hours, reduce to 25–30 synthetic records and 24
cases, retaining every negative category. Preserve two adapters, cited answers,
one reviewed graph, three impact cases, review-date rules and narrow conflict
detection. Use a list as the graph fallback. Skip optional PDF, live connectors,
streaming and exports.

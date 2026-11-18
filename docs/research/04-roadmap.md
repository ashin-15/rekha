# Aignite 2026 — Execution roadmap and acceptance gates

Prepared 17 November 2026. Planning window supplied by the user: 19 November–13 December 2026, inclusive (25 days). Dates below are internal targets, not verified organizer deadlines. Confirm submission format/time separately. This report proposes work; no app, issue tracker or remote repository has been created.

## 1. Deliverable and capacity assumptions

Build an evidence-backed change-impact assistant for a fictional organization. Upload documents and structured ticket/message exports, answer questions with inspectable citations, discover dependencies, flag candidate conflicts and overdue reviews, and show which teams/processes may be affected by a proposed system change. A directed dependency path is evidence of a possible impact, not proof that failure will occur.

Assume each teammate can contribute four focused hours per day: roughly 200 combined person-hours. Budget 140 hours to implementation, 35 to integration/evaluation and 25 to demo/polish/contingency. Coding-agent execution does not remove human review or integration time. These are planning estimates, not promises. If only two hours per person per day are available, use the reduced-scope plan in section 8 from the beginning.

Provisional roles: Ashin owns UI, product experience, fixtures/evaluation and integration configuration; teammate owns API, ingestion, retrieval and dependency logic. Swap the roles if their strengths suggest it. Ashin's evaluation/data work offsets the otherwise heavier backend load. One owner edits each path; sharing concepts does not require sharing file writes. Detailed paths and enforcement belong to the separate ownership report.

Canonical source boundaries for this plan: `apps/web/**` belongs to Ashin, `services/api/**` belongs to the teammate, and `packages/contracts/**` belongs to Ashin as integration owner with joint review before changes. Keep UI tests inside the web scope and API tests/migrations inside the API scope; root/configuration ownership and fixture/evaluation locations must follow the ownership report. The product angle is a focused, inspectable cross-process change investigation workflow. Stale/conflict detection itself is not claimed as novel; existing platforms already offer related capabilities.

Provisional stack: Next.js UI, FastAPI API, PostgreSQL with pgvector and an evidence-bearing relational edge table. A dedicated graph database is optional, not a prerequisite for a small directed traversal. Freeze final choices on day 1 after reviewing the architecture report. Do not adopt multiple retrieval frameworks simply to cover technology keywords.

## 2. Scope decisions before implementation

**Required for the demo:** ingestion from Markdown/text documents and JSON ticket/message exports; stable document/version IDs; semantic search; cited question answering with abstention; dependency graph with evidence; bounded directed impact traversal; candidate conflict and review-due views; two synthetic user roles enforced server-side; a repeatable fixture dataset and evaluation report.

**Optional only after gates pass:** text-extractable PDFs, one live read-only connector, polished graph layouts, streaming answers, exportable impact reports. A JSON export is an import adapter, not a live Slack/Jira integration; label it accurately.

**Out of scope:** production SSO, many OAuth connectors, enterprise deployment guarantees, arbitrary scanned-document OCR, automated source editing, autonomous operational changes, exhaustive process discovery, and guaranteed causal predictions. The system supports decision-making; it does not certify enterprise truth.

## 3. Day-by-day plan

Dates use the user's local calendar (India). Work in small daily branches, merge an integrated slice every day and reserve the final 30 minutes for a joint smoke check. Do not accumulate two independent applications until the final week.

| Date | Ashin: UI/product/integration | Teammate: API/intelligence | Joint exit condition / dependency |
|---|---|---|---|
| Nov 19 | Choose demo story; scaffold web shell; establish ownership and CI | Scaffold API and DB; define core records | Agree API v0, evidence shape, edge direction, error shape, roles; deploy a health-check skeleton |
| Nov 20 | Build mock responses and source drawer; draft 20 fixture records | Implement document/version/chunk persistence and metadata | UI can use schema-valid mocks; import IDs remain stable on repeat upload |
| Nov 21 | Upload/status/source list screens; expand fixtures to 40–60 records | Markdown/text and JSON import adapters; explicit failure states | Two source types appear with origin/version metadata; unsupported input fails visibly |
| Nov 22 | Search page and source highlighting | Embeddings + lexical/vector retrieval, permission filter | Search returns source/chunk IDs; restricted content absent for unauthorized role |
| Nov 23 | Answer view, citation selection, empty/error states | QA prompt, citation validation and insufficient-evidence response | First end-to-end upload → search → cited answer; gate G1 |
| Nov 24 | Write gold query/source labels; evaluate first 15 queries | Tune chunking/retrieval using development split | Baseline scores recorded; choose one dominant failure to fix |
| Nov 25 | Entity drawer and graph mock; label reference edges | Schema-constrained entity/edge extraction with evidence spans | Every proposed edge has direction, type, source version and supporting passage |
| Nov 26 | Graph rendering and evidence inspection | Entity alias matching and bounded traversal | One cross-department dependency path resolves end to end |
| Nov 27 | Impact form and results list | Impact endpoint with traversal direction, hop cap and cycle handling | Expected affected nodes for 3 fixture changes; no infinite cycle traversal |
| Nov 28 | Distinguish confirmed/review-needed edges visually | Edge review state; suppress rejected/superseded edges | Demo can inspect and reject an unsupported edge; graph updates consistently |
| Nov 29 | Compare graph-assisted and retrieval-only answers | Fix missing/incorrect edges from evaluations | Gate G2: useful, evidence-backed change-impact slice; choose scope cuts now |
| Nov 30 | Conflict comparison UI with both passages | Candidate conflict detection on same subject/property/scope | Show conflicting claims as candidates, not automatically decide truth |
| Dec 1 | Review-due/document status UI | Review-date/version rules; current/superseded document handling | Old age alone is labeled review-needed, not false/outdated fact |
| Dec 2 | Owner/team action list and uncertainty wording | Cross-department owner lookup using approved edges | Impact result names owners only where sources support the mapping |
| Dec 3 | Human review of conflict and no-conflict fixture pairs | Reduce false positives; handle differing scopes/effective dates | Gate G3: trustworthy candidate alerts; feature scope freezes |
| Dec 4 | Role-switch UX and restricted-source tests | Enforce permissions in retrieval, graph, citations and caches | No fixture leakage across all routes; never rely on hiding UI alone |
| Dec 5 | Reimport/delete workflow and status clarity | Idempotency, changed versions, deletion invalidation | Deleted/superseded source removed from active retrieval/edges as defined |
| Dec 6 | Accessibility basics, mobile fallback list, error recovery | Timeouts, retries, quotas and bounded query costs | Network/LLM failure produces useful error; no stuck processing spinner |
| Dec 7 | Run held-out evaluation and record actual measurements | Address correctness/security blockers only | Gate G4: release candidate; no new dependencies or schema expansions |
| Dec 8 | Repair UI/evaluation regressions | Repair backend/evaluation regressions | Re-run affected cases plus smoke suite; preserve held-out results history |
| Dec 9 | README setup, demo storyboard, screenshots | Fresh setup/deploy test, seed/reset command | Both teammates can boot a clean environment independently |
| Dec 10 | Full rehearsal; draft pitch and measured claims | Observe traces, address demo path instability | Gate G5: successful timed demo twice; feature/code freeze except blockers |
| Dec 11 | Record backup demo; finalize visuals | Verify deployed seed, secrets config, rollback copy | Demo artifact and running app match; cached/fallback outputs labeled |
| Dec 12 | Assemble required submission items after checking organizer rules | Final smoke check and tagged release candidate | Submission ready one day early; no architecture refactors |
| Dec 13 | Submit according to verified deadline; retain confirmation | Support submission and last critical issue only | Preserve final version, README and evidence of submission |

## 4. Issue-ready backlog

Create these as Git issues after the repository exists. Each issue should contain allowed paths, owner, contract version, dependencies, acceptance criteria and a short test/demo command. Estimates are relative sizing, not guaranteed hours.

| ID | Owner | Depends on | Acceptance criteria |
|---|---|---|---|
| P01 Contract and skeleton | Ashin integration; API definitions supplied by teammate | None | Versioned request/response examples; stable IDs and evidence schema agreed; UI mock and API validate the same fixtures; empty environment starts |
| P02 Fixture corpus and labels | Ashin | P01 | 40–60 clearly synthetic records; linked source manifest; versions, aliases, contradictions, cycles and restricted records included; gold labels reviewed by teammate |
| P03 Ingestion | Teammate | P01 | Two format adapters; original metadata retained; processing state and errors surfaced; same content reimport does not multiply active chunks |
| P04 Search and cited QA | Teammate | P03 | Server permission filter; query returns chunk IDs; final citations resolve to accessible current versions; no evidence returns explicit uncertainty |
| P05 Knowledge UI | Ashin | P01 mocks; P04 for integration | Upload/search/answer/source inspection usable; keyboard access to citations; loading, empty, error states; can verify a claim without leaving the workflow |
| P06 Evidence graph | Teammate | P03, P02 | Typed nodes/edges; every asserted relation has support; alias ambiguity stays unresolved or review-needed; rejected evidence does not silently remain active |
| P07 Impact workflow | Ashin UI; teammate API, separate files | P06 | Bounded directed traversal; cycles safe; all shown paths have evidence; UI says possible impact, separates unsupported assumptions, lists source-backed owners |
| P08 Documentation health | Teammate logic; Ashin UI | P03, P05 | Candidate conflict shows two passages and scope/time qualifiers; review-due is distinct from wrong; supported supersession can mark replaced version |
| P09 Access and lifecycle | Teammate API; Ashin adversarial cases | P04, P06 | Retrieval/graph/citation endpoints prevent role leakage; caches scoped; deletion/reimport invalidates relevant active state; test the API directly |
| P10 Evaluation and release | Ashin harness/report; teammate fixes | P02 and feature slices | Holdout results saved, denominators visible; clean boot verified; demo rehearsed; measured claims match output; known limits in README |

When a task needs an unowned file change, the agent records the required change and stops modifying that file. The owner makes the change in a separate small PR. Contract revisions should land before consumers change. Each teammate reviews the other's integration PR; both should understand the demo path.

## 5. Evaluation dataset and gates

Use one coherent fictional company: an ordering service depends on an authentication service and a payment provider; invoicing and customer support depend on resulting order events. Include technical runbooks, project notes, ticket exports and message exports with explicit dates and owners. Plant an authentication API version migration, a superseded runbook, a timeout discrepancy and a missing recovery procedure.

Create **48 evaluation cases**: 12 direct retrieval/QA; 8 cross-source questions; 8 change-impact cases; 8 documentation-health cases (4 real scoped conflicts, 4 apparent conflicts explained by version/environment/time); 6 insufficient-evidence questions; 6 permission adversarial cases. Split 32 development / 16 held-out cases, stratified across categories. Add deterministic lifecycle and graph-unit checks separately. A tiny synthetic benchmark establishes repeatability, not enterprise-wide accuracy.

For every case, record case ID, authorized role, question/change, expected source/version IDs, relevant passages, acceptable claims, forbidden claims, expected nodes/edges where applicable, and expected abstention. Label reference facts manually; model-generated labels need human review. Keep lexical variants and a few distracting near-matches in holdout. Do not repeatedly tune against holdout; if it becomes development data, add a fresh small holdout set.

Microsoft's evaluation guidance separates retrieval quality from answer groundedness, relevance and completeness [1]. Ragas faithfulness assesses whether response claims are supported by retrieved context [2]. Apply that separation: a fluent answer may be wrong because retrieval missed the document or because generation exceeded its evidence. Automated LLM judging can help triage but human-review all demo claims and ambiguous cases.

The following thresholds are proposed internal targets, not external benchmarks:

| Gate | Target and measurement | Failure action |
|---|---|---|
| G1, Nov 23 | Import two formats; 10 smoke questions; every displayed citation resolves; unsupported question abstains | Stop graph work for one day; repair ingestion/citations |
| G2, Nov 29 | At least 80% relevant-source recall at top 5 on labeled retrieval cases; at least 90% shown edge precision against manually verified supported edges; 3 impact fixtures return expected paths | Simplify extraction to fewer relation types; allow reviewed edges; cut live connector/PDF work |
| G3, Dec 3 | Both passages visible for all conflict alerts; at least 3/4 planted conflicts detected and at most 1/4 scoped non-conflicts incorrectly flagged on the full fixture suite | Keep narrow property-specific conflict rules; mark uncertainty; remove broad contradiction claims |
| G4, Dec 7 | Zero restricted source/claim/node leakage in all permission cases and direct endpoint checks; zero broken displayed citations; at least 90% manually checked factual claims supported; at least 5/6 unanswerable cases abstain across full fixture suite | Block release on leakage; cut optional functionality to fix trust failures |
| G5, Dec 10 | Clean boot by both people; two uninterrupted demo runs; measured answer latency and token use logged for at least 20 runs with model/hardware stated | Reduce dataset or request scope; use clearly labeled recorded backup; disclose limitations |

Report full-suite and held-out results separately with numerator/denominator; do not conceal a small sample behind a percentage. Measure retrieval-only versus graph-assisted performance on the same impact/cross-source cases to show whether the graph helps. Do not invent an improvement if results are flat. Claim precision should count unsupported factual assertions, not just citation presence. Graph precision should assess whether the passage supports the particular direction/type, not merely whether it mentions both entities. Recall matters too: report missed known reference dependencies so a sparse high-precision graph cannot masquerade as complete.

## 6. Demo narrative (approximately five minutes)

1. **Problem, 30 seconds:** an authentication API change crosses engineering, orders and support; the relevant knowledge is scattered.
2. **Ingest, 40 seconds:** show two source types and their metadata. Use pre-ingested data for time but demonstrate one small live import if reliable.
3. **Ask, 50 seconds:** ask who owns the migration and what current guidance says. Open a citation to the exact version and passage.
4. **Impact, 80 seconds:** select the authentication service. Display a bounded dependency path to order processing and support, inspect one edge and show affected owners. Explain that this is evidence-backed potential impact.
5. **Resolve uncertainty, 60 seconds:** show conflicting timeout claims, their environment/version differences, and a review-due runbook. Ask about an undocumented recovery step and get an honest knowledge-gap response.
6. **Proof and limits, 40 seconds:** show measured evaluation results, one permission-filtered view, scope limits and next steps.

Use a rehearsed input sequence but allow a related unscripted query. Do not hardcode answers while presenting them as model inference. Distinguish precomputed extraction, cached responses and live generation. Keep a screen recording for network failure and identify it as recorded.

## 7. Daily working protocol

At the start of each session, agree the one integration outcome and the API contract version. Each person gives their coding agent one bounded issue with explicit allowed paths, acceptance criteria and a small relevant context set. Review the resulting diff, run the relevant checks and open a small PR. End with one combined happy-path check and one negative case. Record a three-line handoff: what changed, what now works, what is blocking the other owner.

Track feature completeness and uncertainty separately: “endpoint exists” is not “extraction is accurate.” Keep a short risk log for retrieval failures, unsupported graph edges, false conflict alerts, leaking restricted data and stale caches. Agent output requires review, especially migrations, authorization and generated dependency claims.

## 8. Contingency and reduced-scope plan

If capacity is about 100 combined hours, retain two adapters, search/cited QA, one reviewed dependency graph, three impact scenarios, explicit review-date rules and a narrowly defined conflict detector. Use a list/table as the authoritative graph UI, with a simple visual graph optional. Reduce the corpus to 25–30 records and cases to 24 while preserving every negative-case category. Skip PDFs, streaming, live connectors, advanced extraction, exports and sophisticated graph layout. Preserve citations, server-side role checks and honest abstention.

If G1 slips by more than one day, cut optional formats and connector work immediately. If G2 slips, constrain relation extraction to system dependency and team ownership; use human-confirmed edges and disclose the review requirement. If conflict accuracy remains weak, demonstrate candidate retrieval plus side-by-side evidence, not automatic truth adjudication. If deployment is unstable, prioritize a reproducible local demonstration and verify organizer requirements; do not assume local delivery is accepted.

Do not replace a failed core capability with an unlabeled mock. A smaller honest demonstration is stronger evidence than a broader interface whose outputs cannot be reproduced.

## References

Accessed 17 November 2026. The schedule, dataset, thresholds and staffing choices are this report's proposals; sources support evaluation concepts only.

1. Microsoft Learn, “Retrieval-Augmented Generation (RAG) evaluators”: https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-evaluators/rag-evaluators?view=foundry
2. Ragas, “Faithfulness”: https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/

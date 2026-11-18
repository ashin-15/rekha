# Aignite 2026 research pack

Prepared 17 November 2026 for Ashin and one teammate. Build window supplied by the user: 19 November–13 December 2026. Four separate research agents completed the reports below. Separate chat creation was unavailable; these are separate deliverables, not separate sidebar chats. No app or remote repository has been created.

## Read these reports

| Task | Report | What it resolves |
|---|---|---|
| 1 | [Team ownership](01-team-ownership.md) | Exact write scopes, Git integration, AGENTS.md and CODEOWNERS templates, enforcement and kickoff prompts |
| 2 | [Ecosystem](02-ecosystem.md) | Nine products/frameworks, 25 primary sources, documented tradeoffs, unknowns and differentiation |
| 3 | [Architecture](03-architecture.md) | Ingestion, retrieval, evidence graph, API/schema, permissions, lifecycle and bounded impact analysis |
| 4 | [Roadmap](04-roadmap.md) | All 25 build dates, owner tasks, issue acceptance criteria, evaluation gates and demo plan |

## Recommended decision

Build an evidence-backed change-impact assistant for a fictional organization. Demonstrate: proposed authentication change → potentially affected ordering/billing/support processes → inspectable dependency evidence → conflicting or superseded instructions → documented owners and review actions.

The exact fictional story in the reports is illustrative. Freeze one coherent authentication-change story before writing fixtures; do not implement several separate demo scenarios. Use 40–60 short synthetic records across Engineering, Finance and Support.

Existing products cover much of the track already. The ecosystem report distinguishes direct enterprise-search competitors from retrieval libraries and adjacent catalog/lineage tools. The proposed differentiator is a focused and testable investigation workflow, not a claim that graphs, RAG, conflict detection or impact analysis are new.

## Canonical implementation decisions

These decisions reconcile suggestions across the four reports. The ownership report governs path permissions; the architecture report governs endpoint names; the roadmap governs dates, dataset and evaluation thresholds.

| Decision | Agreed starting point |
|---|---|
| Ashin's normal write scope | `apps/web/**`, `fixtures/**`, `tests/e2e/**`, `docs/product/**`, `docs/demo/**` |
| Teammate's normal write scope | `services/api/**`, `docs/backend/**`; includes backend tests, migrations and Python dependencies |
| Integration write scope | Ashin in explicitly scoped integration tasks: `packages/contracts/**`, `.github/**`, `infra/**`, `scripts/**`, and named root files |
| Shared changes | One writer, joint review; consumers read agreed versioned contracts and examples |
| Stack | Next.js/TypeScript, FastAPI, PostgreSQL + pgvector; relational evidence edges first |
| Ingestion | Markdown/text and JSON ticket/message exports; PDF and live connectors optional after core gates |
| Graph semantics | `A depends_on B`: a change to B may affect A; traverse incoming dependency edges |
| Trust | Every asserted edge/answer has source-version evidence; permissions apply before retrieval and traversal |
| Scope of impact | Possible exposure through documented dependencies; never guaranteed failure or causal simulation |
| Evaluation | 48 cases, 32 development / 16 held out; deterministic lifecycle checks separately |
| Capacity | Roadmap assumes four focused hours/person/day; use its reduced plan if closer to two |

Instructions and CODEOWNERS do not enforce per-file write permissions. For literal isolation, use separate agent environments with read-only repository access except assigned writable paths; use CI to reject out-of-scope patches before merge. Do not describe advisory scope as hard isolation.

## First implementation session

1. Confirm which person prefers UI/product/integration versus backend/intelligence; swap names if appropriate.
2. Create the Git repository and proposed folders. Replace GitHub handle placeholders only after actual handles are known.
3. Agree `packages/contracts/openapi.yaml`: IDs, versioned evidence, job status, errors, permissions and dependency direction. Use the architecture report's endpoint names.
4. Create schema-valid mocks and a small fixture corpus. Start both coding agents using the ownership report's prompts and allowlists.
5. Deliver one complete upload → retrieval → cited answer → source inspection slice before expanding the graph workflow.

## Delivery checkpoints

| Date | Required result |
|---|---|
| Nov 23 | Two import formats and first cited-answer slice |
| Nov 29 | Evidence-backed dependency and impact workflow |
| Dec 3 | Scoped conflict/freshness review; feature scope frozen |
| Dec 7 | Release candidate and recorded held-out evaluation |
| Dec 10 | Repeatable demo and code freeze except blockers |
| Dec 12 | Submission materials ready |
| Dec 13 | Submit against organizer-confirmed time and requirements |

Submission time, organizer reuse rules, actual daily availability, teammate strengths, budget and deployment target remain unverified. These do not block the research plan; settle them before implementation commitments. No measured performance results are claimed.

## Completion checkpoint

All four requested research/planning workstreams are complete and reconciled. The reports contain linked primary sources and distinguish proposals from product facts. Further work is implementation, not unfinished research. This local directory was explicitly requested by the user.

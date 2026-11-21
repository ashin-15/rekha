# Rekha hackathon codebase analysis

**Track:** Intelligent Enterprise Knowledge & Process Dependency Intelligence Platform  
**Code reviewed:** Aignite `61d4dd3` on `main`, aligned with the refreshed `origin/main`. **API contract:** OpenAPI `0.1.0`. Rekha is the presentation identity defined in [DESIGN.md](../../../DESIGN.md).

## Problem and product fit

A release owner retiring a legacy login token must find the affected workflows, confirm their owners, and resolve conflicting instructions. Those facts live in different teams’ records. Rekha brings the investigation into one workspace. It turns supported source files into searchable passages and documented relationships, then lets the reviewer open the passage behind an answer, dependency or finding.

The synthetic demo starts with the Production Auth API. Ordering and Invoicing directly depend on it for a legacy token. Support Console depends on Invoicing for invoice status. The resulting review involves Checkout, Billing Operations, and Billing Support. Two production policies give different token lifetimes, 30 and 60 minutes, and the findings desk lets a reviewer compare and record a decision. [Demo runbook](../README.md) · [Synthetic source corpus](../../../fixtures/p02a/)

## Architecture and processing

| Layer | Implementation |
| --- | --- |
| Web workspace | Next.js 16, React 19 and TypeScript provide intake, search and Q&A, impact, findings, and evidence views. The same-origin proxy forwards allowlisted live operations to FastAPI. The workspace also has a separately labeled mock mode. [Workspace](../../../apps/web/src/ui/workspace.tsx) · [Proxy](../../../apps/web/app/api/workspace/%5B...operation%5D/route.ts) |
| API and ingestion | FastAPI, Pydantic and Psycopg handle contract validation, demo principals and ingestion jobs. Markdown/text and structured ticket/message JSON exports go into a durable queue. A separate Python worker records exact line and character spans and activates an indexed source version transactionally. Failed replacement preserves the previous active version. [API](../../../services/api/main.py) · [Parser](../../../services/api/p03/intake.py) · [Worker](../../../services/api/p03/worker.py) |
| Persistence | PostgreSQL holds grants, source versions, jobs, searchable passages, relational graph assertions, claims and reviews. A private content-addressed filesystem stores original bytes. Neon is a documented PostgreSQL configuration with a recorded smoke check. [Migrations](../../../services/api/migrations/README.md) · [Blob storage](../../../services/api/p03/blobs.py) · [Neon setup](../../product/neon-setup.md) |
| Retrieval and AI | Authorized active passages rank by PostgreSQL full-text and trigram similarity, combined by reciprocal rank fusion. The default question path is rule-based and extractive. Optional Ollama and Groq adapters receive bounded authorized excerpts with retrieval-only or graph-assisted context. They select excerpt IDs or make a structured decision on a proof group. The server validates support and rechecks visibility before returning exact cited text or abstaining. [Retrieval](../../../services/api/p04/evidence.py) · [Default answer path](../../../services/api/p04/questions.py) · [Model path](../../../services/api/p04/model_questions.py) |
| Dependency intelligence | Deterministic extraction recognizes systems, teams, projects and documents and stores typed assertions with source evidence. A stored `depends_on` edge points from consumer to provider. Impact starts at the changed provider and traverses accepted incoming dependencies within the chosen environment and effective time. The walk is cycle-safe, has a three-hop contract limit, and exposes owner evidence and cutoff reasons. [Extractor](../../../services/api/p06/extract.py) · [Scoped graph](../../../services/api/p06/graph.py) · [Impact](../../../services/api/p07a/impact.py) |

## Implementation status

| Status | Scope |
| --- | --- |
| **Implemented** | File and export ingestion, job status, source replacement/deletion, ranked search, cited extractive answers and abstention, bounded dependency paths, freshness and rule-based conflict findings, and persisted human reviews. Engineering can review. Support is read-only and grant-scoped. [Findings and review](../../../services/api/p08a/issues.py) · [Source lifecycle](../../../services/api/p03/deletion.py) |
| **Partial / experimental** | Natural-language questions use lexical ranking today. Answer and graph coverage depend on supported patterns. The graph API exposes a bounded neighborhood, while the browser presents impact paths. Ollama has recorded synthetic evaluation. Groq is implemented with adapter tests and still needs live G1/G4 qualification. The graph-assisted evaluation does not establish a quality gain. [Model comparison](../../backend/p10-model-comparison.md) · [G5 record](../../product/g5-verification.md) |
| **Future** | Native connectors with source ACL sync, embedding-based semantic search, broader document and relation support, enterprise identity, and deployment and scale validation. The system maps documented teams and projects. Employee-level directory mapping and causal outage prediction are outside the demonstrated workflow. [Requirements](../../REQUIREMENTS.md) · [Roadmap](../../ROADMAP.md) |

## Evidence and limits

- **Recorded synthetic evaluation.** The extractive candidate documented on `cb4a51b` passed 44/48 refreshed-suite cases, including 12/16 on the refreshed holdout, plus 35/35 direct masked-evidence probes. The earlier `a94152d` browser run checked 8/8 rendered dependency hops, detected 4/4 fixture conflicts and flagged 0/4 decoys. These results apply to the documented datasets and revisions. [Roadmap evidence](../../ROADMAP.md#evaluation-gates)
- **Demo evidence.** Three browser captures from the synthetic extractive baseline `aa62c63` show the Ordering citation, the indirect Support path, and the production token conflict. The permission boundary and review persistence were checked in the recorded browser walkthrough. [Original verification record](Codebase-Analysis.md#verification-for-this-deck) · [Walkthrough](../../../tests/e2e/p10_g5_walkthrough.py)
- **This review.** Static source and documentation review, a refreshed upstream comparison, and an empty code diff between the capture baseline and the reviewed revision for `apps/web`, `services/api`, `packages/contracts`, `fixtures`, and `tests/e2e`. Browser and model runs were sourced from the recorded evaluations. Independent presenter rehearsals and the full Neon seed remain open.

# Slide-to-code traceability

The deck uses OpenAPI `0.1.0` and source snapshot `aa62c63`. Speaker notes are embedded on every slide. The suggested delivery times total about 6 minutes 34 seconds.

| Slide | Claim or visual | Source of truth |
| --- | --- | --- |
| 1. Aignite | Change investigation combines sources and dependency paths. | [Workspace](../../../apps/web/src/ui/workspace.tsx), [demo runbook](../README.md). The cover is an editable concept diagram. |
| 2. Three teams | Synthetic legacy-token scenario spans checkout, billing and support. | [Ordering](../../../fixtures/p02a/02-ordering.md), [Invoicing](../../../fixtures/p02a/03-invoicing.md), [Support](../../../fixtures/p02a/04-support.md). |
| 3. Change review | Cited answers, dependency paths and human review live in one workspace. | [Query desk](../../../apps/web/src/ui/query-desk.tsx), [Impact desk](../../../apps/web/src/ui/impact-desk.tsx), [Findings desk](../../../apps/web/src/ui/findings-desk.tsx). |
| 4. Upload to evidence | Version identities, queued indexing and atomic activation yield cited evidence. | [Parser](../../../services/api/p03/intake.py), [jobs](../../../services/api/p03/jobs.py), [worker](../../../services/api/p03/worker.py). |
| 5. Architecture | Web proxy, FastAPI, PostgreSQL, worker, shared raw storage and opt-in answer providers. | [Proxy](../../../apps/web/app/api/workspace/%5B...operation%5D/route.ts), [API](../../../services/api/main.py), [migrations](../../../services/api/migrations/README.md), [blobs](../../../services/api/p03/blobs.py), [provider adapters](../../../services/api/p04/model_questions.py). |
| 6. Source citation | An answer opens an exact active-version passage. | [Evidence resolver](../../../services/api/p04/evidence.py), [citation dialog](../../../apps/web/src/ui/evidence-dialog.tsx). Image is a live browser capture from the synthetic Ordering question. |
| 7. Dependencies | Auth has direct Ordering and Invoicing consumers and an indirect Support Console path. | [Extraction](../../../services/api/p06/extract.py), [graph scope](../../../services/api/p06/graph.py), [impact](../../../services/api/p07a/impact.py), [fixture runbook](../README.md). Diagram is an editable redraw of the verified synthetic paths. |
| 8. Question pipeline | Full-text and trigram ranking, default extractive Q&A, abstention and structured model selection. | [Evidence](../../../services/api/p04/evidence.py), [questions](../../../services/api/p04/questions.py), [model questions](../../../services/api/p04/model_questions.py), [frozen evaluation](../../product/g5-verification.md). |
| 9. Auth retirement demo | Live impact paths include dependency and owner evidence. | [Impact desk](../../../apps/web/src/ui/impact-desk.tsx), [walkthrough assertions](../../../tests/e2e/p10_g5_walkthrough.py). Image is a live capture of the synthetic impact result. |
| 10. Conflict review | Scoped claim comparison and a recorded human decision. | [Claims](../../../services/api/p08a/claims.py), [issues/reviews](../../../services/api/p08a/issues.py), [findings desk](../../../apps/web/src/ui/findings-desk.tsx). Image is a live capture of the two synthetic policies before review. |
| 11. Progress | Current-run backend and browser results, remaining product and verification work. | [Test guide](../../../services/api/tests/README.md), [current-run verification](Codebase-Analysis.md#verification-for-this-deck), [G5 record](../../product/g5-verification.md). |
| 12. Close | Source, dependency, decision. | Summary of the [demo runbook](../README.md) and [live browser walkthrough](../../../tests/e2e/p10_g5_walkthrough.py). |

## Rekha presentation

[Rekha-Hackathon.pptx](Rekha-Hackathon.pptx) follows the sign-in team from
its plan to retire an old token through the change review in seven slides.
It uses the same OpenAPI `0.1.0` baseline and sample scenario, and follows
the [PDF layout reference](../../../reference.pdf) and
[Rekha design guidelines](../../../DESIGN.md).

| Rekha slide | Visual or story beat | Original slide sources above |
| --- | --- | --- |
| 1 | The old login token and the three teams | 1–3 |
| 2 | Record to Cited Evidence Pipeline | 4 |
| 3 | Rekha System Architecture | 5 |
| 4 | The Checkout guide, with a live citation capture | 6 |
| 5 | Production Dependency & Change Impact Graph | 7 and 9 |
| 6 | Grounded Q&A & Conflict Verification Flow | 8 and 10 |
| 7 | Who joins the change review | 11 and 12 |

The slide 7 speaker notes include the verification results and remaining
work. Suggested delivery time is 3 minutes 40 seconds.

## Judging deck review copy

[Rekha-Judging-Deck-Theertha.pptx](Rekha-Judging-Deck-Theertha.pptx)
is a review copy of the 11-slide [upstream judging deck](Rekha-Judging-Deck.pptx)
at `050a31d`, using OpenAPI `0.1.0` as the implementation reference. The idea
pitch describes a proposed MVP and post-hackathon capabilities; its layout,
illustrative scenario, and source deck are preserved.

- Slides 7 and 10 include knowledge gaps among proposed future review findings.
- Slide 8 describes optional model selection of authorized excerpts, consistent
  with the current evidence-bounded implementation; its speaker notes also
  describe server validation and abstention.

Ashin manually verified the presentation, as confirmed by Theertha. The
original judging deck remains the one linked from the root README.

A subsequent design-only pass increased selected small labels and body text on
slides 6, 7, 8 and 10. The slide text, speaker notes, diagram layout and logo
are unchanged. Ashin’s manual verification covers the final presentation.

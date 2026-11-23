# TODO: Bring Glean’s search and evidence patterns to Rekha

- **Status:** R2 implemented. Source filtering and later work are planned.
- **First owner:** Ashin, `ashin-product`
- **Current API contract:** OpenAPI `0.1.0`

## 1. Connect abstained answers to source search

- [x] Add **Search source passages** to insufficient evidence, conflicting evidence, and scope-required answers.
- [x] Restore the exact submitted question as editable text, focus Search, and wait for explicit submission.
- [x] Label each search hit with the source origin and open the exact evidence ID and version through the existing citation flow.
- [x] Reuse the OpenAPI `0.1.0` search, question, and evidence endpoints.
- [x] Verify typecheck, production build, and mock and live P05 journeys with the disposable P02 seed. [Verification record](development-roadmap.md#r2-verification)
- [x] Prepare the shared contract handoff for source filtering. [R3 kickoff](feature-prompts/R3.md)

## 2. Add server-side source filtering

**Proposed owner:** Theertha, `backend-api`, after joint contract approval.

- [ ] Agree on an additive source-origin filter for `POST /v1/search` through the shared change procedure. Preserve existing behavior when the filter is omitted.
- [ ] Apply the filter to authorized, active candidates before ranking limits. Verify that a relevant passage outside the unfiltered top ten can surface and that restricted or revoked sources contribute zero results or metadata.
- [ ] Update the web client and mock after the contract lands. Validate the shared examples and run the live search journey under both personas. [Ownership and shared changes](../OWNERSHIP.md#shared-change-procedure)

## 3. Pilot one read-only connector

- [ ] Select one upstream source whose content and permissions can both be synchronized. Reuse Rekha’s worker, stable source keys, versioning, and grants.
- [ ] Verify initial import, content edits, permission-only updates, deletion, duplicate delivery, and restart recovery. Include reconciliation for a missed deletion event.
- [ ] Measure content and permission sync lag separately. Verify that revoked or deleted material disappears from search, citations, and graph evidence once the change is applied. [Glean connector methods](https://docs.glean.com/connectors/about) · [Glean deletion handling](https://docs.glean.com/connectors/crawling-faq)

## 4. Evaluate ranking and workflow extensions

- [ ] Qualify any ranking change against the current baseline with matched questions, corpus, and context budgets. Measure retrieval relevance, claim support, abstention, latency, and provider token counts. Protect the reserved holdout from tuning. In the frozen P10 comparison, graph assistance reduced median input tokens from 850 to 735 while passing 39/48 cases versus 40/48 for retrieval alone. [P10 verification](g5-verification.md#matched-model-comparison)
- [ ] After search and source freshness are qualified, evaluate a read-only change brief assembled from Rekha’s impact paths, owner evidence, and open findings.

## Research basis

Glean’s documented patterns include source-aware search, claim-level citations, hybrid ranking, and connector sync that carries permissions alongside content. Codex blocked the REA browser capture before execution. Authenticated Glean workflows, internal ranking weights, and connector-specific permission timing remain unverified. [Glean search](https://docs.glean.com/user-guide/search/how-to-search-in-glean) · [Glean citations](https://docs.glean.com/user-guide/assistant/glean-chat/glean-chat-citations/glean-citations) · [Glean hybrid retrieval](https://www.glean.com/blog/knowledge-graph-vs-vector-database)

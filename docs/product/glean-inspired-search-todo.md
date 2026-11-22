# TODO: Bring Glean’s search and evidence patterns to Rekha

- **Status:** Planned
- **First owner:** Ashin, `ashin-product`
- **Current API contract:** OpenAPI `0.1.0`

## 1. Connect abstained answers to source search

- [ ] Add a **Search source passages** button to all three abstention states in the Query desk: insufficient evidence, conflicting evidence, and more context needed.
- [ ] On activation, switch to Search, restore the exact submitted question as editable text, and focus the search input. Run the search when the user submits it.
- [ ] Show the source origin beside each search passage using the labels already used in the evidence dialog. Open citations through the existing evidence ID and version ID.
- [ ] Reuse the existing search, question, and evidence endpoints. Keep product changes within `apps/web/**`, `tests/e2e/**`, and `docs/product/**`.
- [ ] Run the required upstream check before editing. Run `npm --prefix apps/web run typecheck` and `npm --prefix apps/web run build` before handoff.
- [ ] Extend the mock and live `p05_workspace.py` journeys. Verify keyboard activation and focus, restoration of the submitted question after input edits, empty search results, exact-version citation opening and focus return, and permission-safe results after switching to Support. Use the disposable P02 seed and development cases. [Browser acceptance guide](../../tests/e2e/README.md)
- [ ] Record verification outcomes and prepare the next-feature kickoff in `docs/product/feature-prompts/` for the backend handoff.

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

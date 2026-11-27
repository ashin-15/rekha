# Glean research and delivered search improvements

R2, R3, and R6 delivered the search and connector improvements below.
Milestone 4 subsequently qualified R8 ranking and the R9 cited change brief.
- **First owner:** Ashin, `ashin-product`
- **Current API contract:** OpenAPI `0.1.0`

## 1. Connect abstained answers to source search

- [x] Add **Search source passages** to insufficient evidence, conflicting evidence, and scope-required answers.
- [x] Restore the exact submitted question as editable text, focus Search, and wait for explicit submission.
- [x] Label each search hit with the source origin and open the exact evidence ID and version through the existing citation flow.
- [x] Reuse the OpenAPI `0.1.0` search, question, and evidence endpoints.
- [x] Verify typecheck, production build, and mock and live P05 journeys with the disposable P02 seed. [Verification record](development-roadmap.md#r2-verification)

## 2. Add server-side source filtering

**Owners:** Theertha for backend, Ashin for web.

- [x] Approve an additive source-origin filter for `POST /v1/search` and preserve existing behavior when the filter is omitted.
- [x] Apply the filter to authorized active candidates before ranking limits. Backend checks cover a relevant passage outside the unfiltered top ten and restricted or revoked sources. [Backend filtering behavior](../backend/README.md#search-by-source-origin)
- [x] Regenerate the R3 client, update the Search selector and mock, validate the shared examples, and run P05 under both personas. [R3 verification](development-roadmap.md#r3-verification)

## 3. Pilot one read-only connector

- [x] Select one read-only WebDAV Markdown collection and map its two reader accounts to Rekha grants. Reuse the worker, stable source keys, and immutable versions.
- [x] Verify initial import, edits, permission-only grant and revocation, duplicate delivery, connector interruption and restart, and offline deletion reconciliation.
- [x] Measure content and permission sync lag separately. Verify that revoked and deleted sources disappear from search, citations, and graph evidence for the affected session. [R6 browser verification](development-roadmap.md#r6-verification) [Glean connector methods](https://docs.glean.com/connectors/about) · [Glean deletion handling](https://docs.glean.com/connectors/crawling-faq)

## 4. Evaluate ranking and workflow extensions

- [x] Qualify focused lexical search on matched development and reserved queries. [R8 ranking evaluation](r8-ranking-evaluation.md)
- In the frozen P10 comparison, graph assistance reduced median input tokens from 850 to 735 while passing 39/48 cases versus 40/48 for retrieval alone. [P10 verification](g5-verification.md#matched-model-comparison)
- [x] Verify a read-only change brief assembled from impact paths, owner evidence, and open findings. [R9 release decision](development-roadmap.md#r9-release-decision)

## Research basis

Glean’s documented patterns include source-aware search, claim-level citations, hybrid ranking, and connector sync that carries permissions alongside content. Codex blocked the REA browser capture before execution. Authenticated Glean workflows, internal ranking weights, and connector-specific permission timing remain unverified. [Glean search](https://docs.glean.com/user-guide/search/how-to-search-in-glean) · [Glean citations](https://docs.glean.com/user-guide/assistant/glean-chat/glean-chat-citations/glean-citations) · [Glean hybrid retrieval](https://www.glean.com/blog/knowledge-graph-vs-vector-database)

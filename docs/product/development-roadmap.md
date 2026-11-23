# Rekha development roadmap

Ashin owns and approves all work in this roadmap. Each task uses the product,
backend, or integration lane for the paths it changes. The order below is
proposed. Delivery is gated by verification.
[File ownership](../OWNERSHIP.md)

## Starting point

Rekha already supports versioned intake, permission-scoped search and cited
answers, dependency paths, documented owners, findings review, and source
replacement and deletion. The new work starts on OpenAPI `0.1.0`. G5 closed
for the frozen P10 candidate. Use its verification record for historical
comparison and rerun affected checks on each new candidate.
[Original roadmap](../ROADMAP.md) · [G5 verification](g5-verification.md)

## Milestone 1 - Make the existing workbench easier to use

| Task | Lane | Scope and exit criteria |
| --- | --- | --- |
| R1 **Affected systems summary** | `ashin-product` | **Verified on the Change Brief candidate.** Use the existing impact response to show one row per affected entity, excluding the changed root and owner-only entities. Show the shortest hop distance, count distinct returned path prefixes, and link visible owners and dependencies to their evidence. List and map selection reveal the existing paths and can be cleared. Keep the proposed change, environment, effective time, and cutoff visible. Verify converging paths, both direct and indirect routes to one entity, missing owners, empty and truncated results, and permission-safe summaries for both personas. The summary adds zero API requests. Selecting a system requests its exact passage through the existing evidence route. |
| R2 **Search from an abstained answer** | `ashin-product` | **Verified on the R2 candidate.** All three abstentions offer an action that restores the submitted question and focuses Search. The search waits for explicit submission. Results show the source origin and open the exact cited version. [Verification](#r2-verification) |

R1 uses the selected Change Brief design for Trace impact. The production build,
typecheck, Chromium mock workbench and theme checks, and P07b mock and live
journeys passed. Live validation covered three development impact cases, eight
hop citations, and reduced Support visibility on the seeded Auth scenario.

Both browser journeys passed on their respective candidates with OpenAPI
`0.1.0`.
[Impact checklist](competitor-inspired-impact-todo.md#1-summarize-affected-systems-from-the-existing-impact-response) ·
[Search checklist](glean-inspired-search-todo.md#1-connect-abstained-answers-to-source-search)

### R2 verification

The R2 worktree was based on `48f31fd`, which includes R1. The package
typecheck, production build, and both Chromium P05 journeys passed.

```sh
npm --prefix apps/web run build
npm --prefix apps/web run typecheck
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/p05_workspace.py mock --base http://127.0.0.1:3315
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/p05_workspace.py live --base http://127.0.0.1:3316
```

The production-mode mock verified keyboard activation at 390 pixels, the
submitted question after edits during a pending answer, explicit search
submission, and focus return after an exact citation. The mock runner
supplied two of the three abstention responses. The live extractive API
returned all three reasons on the P02 development corpus. The run used
PostgreSQL 18.7 with 56 seeded source versions and 38 Support grants.
Engineering opened the restricted Ledger passage. Support got an empty
result for that search and opened an allowed Ordering passage. The existing
G1 browser regression also passed 10 of 10 question cases, opening 10
search and 11 answer citations. This run covered Chromium and synthetic
development cases. [Browser setup](../../tests/e2e/README.md)

## Milestone 2 - Search and import structured evidence

| Task | Lane | Scope and exit criteria |
| --- | --- | --- |
| R3 **Filter search by source origin** | `ashin-integration` → `backend-api` → `ashin-product` | Approve an additive filter for `POST /v1/search`, then implement it in the API before exposing it in the UI. Filter authorized active candidates before ranking limits. Verify that a relevant result outside the unfiltered top ten can surface, omission preserves existing behavior, and a restricted or revoked source contributes zero hits or metadata. |
| R4 **Import a synthetic catalog snapshot** | `ashin-integration` → `backend-api` | Pilot one Backstage descriptor bundle through versioned intake. Map explicit `spec.dependsOn` to directed dependency edges and `spec.owner` to ownership. Preserve the source version and field location. Resolve identity by catalog, kind, namespace, name, and Rekha environment. Verify duplicate delivery, unresolved references, same-name entities, conflicting owners, replacement, deletion, and grants. |
| R5 **Show related work** | `ashin-integration` → `backend-api` → `ashin-product` | After R4 establishes canonical IDs, link visible tickets, decisions, and API relationships to systems as typed context. Verify that shared ownership, ticket assignment, and contextual links create zero operational dependency paths. Open the active citation for each displayed association. |

For each contract change, Ashin approves the exact shared paths, compatibility
plan, and examples before backend and web work proceed in their own lanes.
[R3 contract kickoff](feature-prompts/R3.md) ·
[Source filter checklist](glean-inspired-search-todo.md#2-add-server-side-source-filtering) ·
[Catalog and related-work checklist](competitor-inspired-impact-todo.md#2-import-declared-dependencies-and-link-related-work)

### R3 verification

The R3 contract and API landed on local main. The product worktree adds
**Source origin** to Search and preserves explicit submission and exact
citations. Typecheck, production build, and P05 mock and live browser
journeys passed using Chromium-based Brave. The live API and worker used
PostgreSQL 18.7 with lexical retrieval, 56 seeded P02 source versions, and
38 Support grants. Engineering opened the restricted
Ledger citation under the Markdown filter. Support received an empty page
for the same search and opened a granted Ordering citation under that
filter. The G1 regression passed all ten question cases. [Commands and
scenarios](../../tests/e2e/README.md)

R4 catalog support in the web workspace is a separate product task.
[R4 web kickoff](feature-prompts/R4.md)

R5's OpenAPI contract landed on local main in `c3621a3`. Review that contract
before opening backend implementation. [R5 contract guide](../../packages/contracts/README.md#r5-related-work)

## Milestone 3 - Synchronize one source

**R6 Read-only connector pilot.** Use `backend-api` and open a separate
`ashin-integration` task if shared configuration or contract changes are
needed. Choose one provider that exposes content and access permissions and
define how its identities map to Rekha grants before import. Reuse the
worker, stable source keys, versioning, and grants. The provider and pilot
credentials are open decisions.

Verify initial import, edits, permission-only updates, deletion, duplicate
delivery, interruption and restart, and reconciliation after a missed
deletion. Measure content and permission sync lag separately. Once revocation
or deletion is applied, affected sources must disappear from search,
citations, and graph evidence for the affected session. Advance beyond the
pilot only after live permissions and recovery checks pass.
[Connector checklist](glean-inspired-search-todo.md#3-pilot-one-read-only-connector)

## Milestone 4 - Qualify model assistance

| Task | Lane | Scope and exit criteria |
| --- | --- | --- |
| R7 **Reviewed edge proposals** | `backend-api` | Run a disabled-by-default extractor alongside the deterministic baseline. Validate edge kinds, direction, scope, active source version, and exact supporting span. Require human acceptance before a proposal can feed traversal or graph-assisted retrieval. Test multiple documents supporting the same edge, version replacement, grant revocation, deletion, indexing retries, and removal of the final visible support. Record supported new edges, false proposals, review effort, worker latency, and provider tokens. |
| R8 **Qualify ranking changes** | `backend-api` for candidates and `ashin-product` for evaluation | Compare the current baseline and candidate on matched questions, corpus, and context budgets. Measure retrieval relevance, factual support, abstention, latency, and provider-reported tokens for model-backed calls. Set acceptance targets before tuning and reserve holdout cases for final evaluation. Confirm zero permission regressions and exact citation resolution. |
| R9 **Cited change brief** | `ashin-product` for the workflow, with scoped backend or integration tasks if needed | After R7 and R8 pass and the source freshness and permission checks are satisfied, pilot a read-only brief for the proposed change. Build it from returned impact paths, visible owners, and open findings. Every factual claim opens its cited evidence. Show missing evidence, disagreement, and truncated coverage in the brief. |

[Graph extraction checklist](competitor-inspired-impact-todo.md#3-qualify-model-proposed-graph-edges) ·
[Ranking and brief checklist](glean-inspired-search-todo.md#4-evaluate-ranking-and-workflow-extensions) ·
[P10 matched comparison](g5-verification.md#matched-model-comparison)

## Verification and handoff

- For R1 and R2, run `npm --prefix apps/web run typecheck` and
  `npm --prefix apps/web run build`. Run `p07b_impact.py` for R1 and
  `p05_workspace.py` for R2 in mock and live modes. Include keyboard use,
  narrow viewports, exact citations, and Engineering and Support visibility.
- For API and contract work, validate shared examples, run the affected API
  and worker tests, and run the live browser journey on a disposable database
  and private synthetic source storage. Verify permission enforcement in API
  responses and browser metadata. Block release on a permission leak,
  broken displayed citation, or stale evidence after an applied lifecycle
  change.
- Keep one active task per worktree. Record the candidate revision, contract
  version, commands and results, and remaining limits. Update affected run
  and setup guides and prepare the next task's kickoff at feature handoff.
  Existing sign-in work is outside this roadmap.

[Browser test guide](../../tests/e2e/README.md) ·
[Backend test guide](../../services/api/tests/README.md) ·
[Contract examples and validation](../../packages/contracts/README.md)

## Research evidence

REA captured public Rovo and Ardoq material and the Neo4j onboarding flow.
Glean's browser capture was blocked and ServiceNow's capture stopped at the
loading and cookie screen. Those workflow ideas come from written
documentation. Backstage and LightRAG findings draw on upstream source and
documentation. Authenticated competitor workflows remain unverified.
[Impact study evidence and limits](competitor-inspired-impact-todo.md#evidence-and-limits) ·
[Glean research basis](glean-inspired-search-todo.md#research-basis)

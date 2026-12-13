# Rekha development roadmap

Ashin owns and approves all work in this roadmap. Each task uses the product,
backend, or integration lane for the paths it changes. The order below is
proposed. Delivery is gated by verification.
[Repository instructions](../../AGENTS.md)

## Starting point

Rekha already supports versioned intake, permission-scoped search and cited
answers, dependency paths, documented owners, findings review, and source
replacement and deletion. The new work starts on OpenAPI `0.1.0`. G5 closed
for the frozen P10 candidate. Use its verification record for historical
comparison and rerun affected checks on each new candidate.
[Original roadmap](../ROADMAP.md) · [G5 verification](g5-verification.md)

## Milestone 1 - Make the existing workbench easier to use

**Closed.** R1 and R2 both passed mock and live Chromium acceptance against
the same production web build from `c3621a3` and OpenAPI `0.1.0`.

| Task | Lane | Scope and exit criteria |
| --- | --- | --- |
| R1 **Affected systems summary** | `ashin-product` | **Verified on the Change Brief candidate.** Use the existing impact response to show one row per affected entity, excluding the changed root and owner-only entities. Show the shortest hop distance, count distinct returned path prefixes, and link visible owners and dependencies to their evidence. List and map selection reveal the existing paths and can be cleared. Keep the proposed change, environment, effective time, and cutoff visible. Verify converging paths, both direct and indirect routes to one entity, missing owners, empty and truncated results, and permission-safe summaries for both personas. The summary adds zero API requests. Selecting a system requests its exact passage through the existing evidence route. |
| R2 **Search from an abstained answer** | `ashin-product` | **Verified on the R2 candidate.** All three abstentions offer an action that restores the submitted question and focuses Search. The search waits for explicit submission. Results show the source origin and open the exact cited version. [Verification](#r2-verification) |

R1 uses the selected Change Brief design for Trace impact. The production build,
typecheck, Chromium mock workbench and theme checks, and P07b mock and live
journeys passed. Live validation covered three development impact cases, eight
hop citations, and reduced Support visibility on the seeded Auth scenario.

### Milestone 1 closeout

- `npm --prefix apps/web run build` and `npm --prefix apps/web run typecheck`
  passed. The shared OpenAPI validator passed all 61 examples.
- `p07b_impact.py mock` verified the affected-system summary, converging
  paths, shortest hops, missing owners, empty and truncated results, and
  synchronized map and list selection and clearing. The summary issued no
  additional workspace requests before selection. `p07b_impact.py live`
  passed all three development cases, opened eight exact hop citations, and
  verified the restricted Support summary and visible evidence.
- `p05_workspace.py mock` and `p05_workspace.py live` passed. The live run
  covered all three abstention reasons and verified exact citations and
  Engineering and Support visibility. The G1 regression matched 10 of 10
  development questions and opened 10 search and 11 answer citations.
- `rekha_workbench.py` passed at 390, 768, and 1440 pixels in mock mode.
  `rekha_theme.py` passed the keyboard, contrast, and theme behavior checks.

Both modes used `next start` from the same build. The live runs used the
extractive API and a separate indexing worker with disposable PostgreSQL
18.7, seeded through the API with 56 synthetic source versions and 38
Support grants. The expanded R1 assertions reran against the same build.
[Browser commands](../../tests/e2e/README.md)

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

**Closed.** R3, R4 and R5 passed browser acceptance against the live API.

| Task | Lane | Scope and exit criteria |
| --- | --- | --- |
| R3 **Filter search by source origin** | `ashin-integration` → `backend-api` → `ashin-product` | **Closed.** The additive `POST /v1/search` filter, selector, mocks, and permission-scoped browser acceptance passed. [R3 verification](#r3-verification) |
| R4 **Import a synthetic catalog snapshot** | `ashin-integration` → `backend-api` → `ashin-product` | **Closed.** Versioned Backstage intake, canonical identities, exact dependency and owner fields, grant enforcement, web upload, source filtering, replacement, and deletion passed backend and live browser acceptance. [R4 verification](#r4-verification) |
| R5 **Show related work** | `ashin-integration` → `backend-api` → `ashin-product` | **Closed.** The workspace shows permission-scoped ticket, decision, and directed catalog API associations with exact citations. [R5 verification](#r5-verification) |

For each contract change, Ashin approves the exact shared paths, compatibility
plan, and examples before backend and web work proceed in their own lanes.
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

### R4 verification

The API and worker catalog pilot landed in `d2097ef`. All nine R4 backend
scenarios passed on PostgreSQL 18.7. The product consumer supports upload,
source-origin filtering, and exact catalog field citations under OpenAPI
`0.1.0`. The production build and typecheck passed, and mock and live
Chromium accepted the shared catalog fixture at 390 pixels. Live acceptance
covered grants, revocation, whole-snapshot replacement, and deletion. P05
passed in both modes, including all ten live G1 development cases.
[Browser verification](../../tests/e2e/README.md#r4-catalog-browser-acceptance)

### R5 verification

The API (`ff9b709`) and workspace (`75d7f77`) implement the related-work
route under OpenAPI `0.1.0`. Mock and live browsers opened all four
citation types and verified reverse API direction, pagination, the empty
state, and isolation from operational impact paths. A fresh database with
migration 008, a separate worker, and the production web build passed the
live checks for masked roots, grant revocation, stale pagination recovery,
source replacement, and deletion. All 61 contract examples passed.
[Browser verification](../../tests/e2e/README.md#r5-related-work-browser-acceptance) ·
[WebDAV setup](../backend/r6-connector-pilot.md)

## Milestone 3 - Synchronize one source

**R6 Read-only connector pilot.** The pilot polls one authoritative, flat
Markdown WebDAV collection. The inventory account discovers documents.
The connector synchronizes grants using the read access of separate provider
accounts mapped to Rekha Engineering and Support. It reuses versioned
intake, the ingestion worker, and active evidence checks under OpenAPI
`0.1.0`. Pilot verification used synthetic content and credentials.
[Backend operation](../backend/r6-connector-pilot.md) ·
[Connector checklist](glean-inspired-search-todo.md#3-pilot-one-read-only-connector)

### R6 verification

Backend candidate `d58d049` ran with a fresh PostgreSQL 18.7 workspace and
migration 009, WsgiDAV 4.4.1 with cheroot 11.1.2, Next.js 16.4.6 in
production mode, Brave 158.1.100.58, and Playwright 1.65.2. It verified the
initial import, replacement, Support-only grant changes, duplicate poll,
interrupted connector restart, and reconciliation of an offline deletion.
Search, the Markdown source filter, and the dependency map showed only
current, permitted content and exact citations. The browser tested masked requests for previously known
citation and graph IDs after revocation and deletion. It also verified
that a pending replacement was hidden during the worker outage, replay
kept one pending ingestion, and restart made the replacement searchable.

| Loopback observation | Elapsed |
| --- | ---: |
| Start of initial poll to rendered search result | 1,482 ms |
| Provider content edit to rendered replacement passage | 918 ms |
| Provider grant to rendered Support passage | 674 ms |
| Provider revocation to rendered empty Support result | 675 ms |

The runner invoked a poll immediately after each provider mutation. These
single observations include browser rendering and use lexical retrieval.
They establish no scheduled-poll latency target. The pilot fixture exercises
three synthetic files and two mapped persona grants.
[Browser setup and commands](../../tests/e2e/README.md#r6-webdav-connector-browser-acceptance)

## Milestone 4 - Qualify model assistance

| Task | Lane | Scope and exit criteria |
| --- | --- | --- |
| R7 **Reviewed edge proposals** | `backend-api` | Run a disabled-by-default extractor alongside the deterministic baseline. Validate edge kinds, direction, scope, active source version, and exact supporting span. Require human acceptance before a proposal can feed traversal or graph-assisted retrieval. Test multiple documents supporting the same edge, version replacement, grant revocation, deletion, indexing retries, and removal of the final visible support. Record supported new edges, false proposals, review effort, worker latency, and provider tokens. |
| R8 **Qualify ranking changes** | `backend-api` for candidates and `ashin-product` for evaluation | Compare the current baseline and candidate on matched questions, corpus, and context budgets. Measure retrieval relevance, factual support, abstention, latency, and provider-reported tokens for model-backed calls. Set acceptance targets before tuning and reserve holdout cases for final evaluation. Confirm zero permission regressions and exact citation resolution. |
| R9 **Cited change brief** | `ashin-product` for the workflow, with scoped backend or integration tasks if needed | After R7 and R8 pass and the source freshness and permission checks are satisfied, pilot a read-only brief for the proposed change. Build it from returned impact paths, visible owners, and open findings. Every factual claim opens its cited evidence. Show missing evidence, disagreement, and truncated coverage in the brief. |

[R7 worker setup](../backend/r7-edge-proposals.md) ·
[Graph extraction checklist](competitor-inspired-impact-todo.md#3-qualify-model-proposed-graph-edges) ·
[Ranking and brief checklist](glean-inspired-search-todo.md#4-evaluate-ranking-and-workflow-extensions) ·
[P10 matched comparison](g5-verification.md#matched-model-comparison)

### R7 verification

The revised local candidate passed the six-source development browser
journey. It recovered one of two labeled new dependencies with two exact
supporting passages and no false proposals in the review queue. The browser
verified acceptance, rejection, grant removal, replacement, and deletion.
The evaluation records the initial empty result, model tokens, worker time,
and scripted review counts. R8 targets and holdout handling are specified
before ranking tuning.
[Edge proposal evaluation](r7-edge-proposal-evaluation.md) ·
[R8 ranking evaluation](r8-ranking-evaluation.md)

### R8 ranking decision

**GO for the opt-in lexical candidate.** The candidate improved complete
recall@10 from 32/35 to 35/35 on frozen development queries. On the reserved
ranking split both arms scored 7/7. Both splits had zero citation or permission
failures. Development warmed p95 rose from 26.1 ms to 26.6 ms, inside the
10% target. The default search configuration remains lexical.
[Freeze, results and commands](r8-ranking-evaluation.md)

### R9 release decision

**GO for the read-only cited change brief on the qualified local candidate.**
The brief shows both seeded Auth policy passages for Engineering when
tracing Production Auth API. The API normalizes the legacy subject for
that claim type and environment while preserving the finding ID and exact
passages. Support receives neither the conflict nor its metadata.

A freshness finding can match a cited active source version even if its
review date appears in a different passage. The brief reports that findings
without a verified link may be missing. Analyze the change again after
sources change to rebuild the impact evidence from active versions.

OpenAPI remains `0.1.0`. Production build and typecheck passed. Chromium
passed `r9_change_brief.py`, `p07b_impact.py`, and `p08b_findings.py` in mock
and live modes. The R9 run covered both exact Auth citations, current
source-version freshness, narrow layout, keyboard use, pagination, persona
changes, grant revocation, and replacement. A revoked or replaced
citation returned a masked 404. The affected backend findings and impact
suite passed seven tests. The integrated run used both backend worktrees
with the R8 flag enabled and a fresh seed. Its first run timed out waiting
for an Auth citation response, before mutating the seed. The rerun passed
the full journey on that seed.

```sh
npm --prefix apps/web run typecheck
npm --prefix apps/web run build
uv run --isolated --no-project --with playwright --with 'psycopg[binary]' --with httpx \
  python tests/e2e/r9_change_brief.py live --base http://127.0.0.1:3000
```

Run the same script with `mock` against a mock server and substitute
`p07b_impact.py` or `p08b_findings.py` for the adjacent journeys.
Use fresh disposable seeds for tests that import or review sources.
[Live seed instructions](../demo/README.md#start-the-live-demo)

**Milestone 4 deployment record.** Release `m4-8c438e8a` went live on EC2 on
2026-11-23 with R8 focused lexical search enabled and the R9 cited brief
available. The production smoke checks covered service health, both persona
sessions, an exact active citation, and masked restricted evidence.
The seeded Auth conflict and freshness acceptance results above come from
the synthetic workspace.

## Bulk import recovery

The product candidate bounds Knowledge Hub to one upload at a time, four
accepted jobs to track, and two concurrent status checks per open workspace.
Temporary status failures recover automatically. The flow uses OpenAPI
`0.1.0` and the existing durable worker queue.

The 24-file simulated failure run verified throttling, status recovery, and
per-file errors. The 100-file live browser run finished in 56.5 seconds on
disposable PostgreSQL 18.7. All files indexed, three sampled files appeared
in Search, and the browser peaked at one upload and two status requests.
Production rollout and verification remain open. No next feature is agreed.
[Browser checks](../../tests/e2e/README.md#bulk-import-backpressure)
[Production release and operational checks](milestone-4-production.md)

## Knowledge Hub inventory refinements

- KH-01 promotes imports to a header action and opens import/replacement in a
  native modal. Indexing progress and retries continue after it closes. Live
  inventory lifecycle, modal validation, Escape and focus return passed;
  the 24-file mock recovery scenario and P05 mock journey (including drag/drop
  and mobile) passed. Typecheck and the webpack build
  passed. Default Turbopack build is blocked by a CSS-worker socket restriction.
- KH-02 adds short copyable version IDs, relative timestamps with keyboard
  accessible exact-time tooltips, and header refresh. The live inventory check
  passed copying/fallback, timer updates, refresh failure/recovery, replacement,
  deletion, and the 390px layout. Typecheck and webpack build passed.
- KH-03 adds 32px ghost Replace and trash-icon actions, with 44px touch targets.
  Native modal confirmation preserves row geometry through Cancel/Escape,
  pending deletion and failure. The original inline confirmation grew a row
  from 72.8px to 161.1px. The live production browser check passed cancellation,
  focus return, pending guards, failure/retry, successful deletion and cleanup,
  metadata/refresh regression, and desktop/mobile layouts in both themes.
  Typecheck and webpack production build passed.
- [KH-03 prompt and completion record](feature-prompts/KH-03.md). No subsequent
  feature is agreed. Production deployment and verification remain open.
  Contract stays OpenAPI `0.1.0`; no backend or contract changes are requested.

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

## UI layout improvements

Nine sequential product tasks use OpenAPI `0.1.0` unchanged. Each task is
verified and committed before the next starts. From UI-04 onward, wait for
explicit user approval before starting each subsequent task. The user authorized product
changes and a separate integration step restricted to `CHANGELOG.md` per task.
The pre-existing `apps/web/AGENTS.md` change is preserved outside task commits.
Root and package README/setup/test instructions are reviewed for each task;
only affected product-owned instructions are updated. No backend changes.

### UI-06 — completed

Impact Studio keeps its configuration beside results at 960px of available
workspace width and stacks the panels below that. Configuration remains
mounted for reanalysis; Related work follows the workspace. OpenAPI remains
`0.1.0`. The production mock build, typecheck, impact journey, workbench,
hydration, theme and four-width layout checks including reanalysis passed.
The P07b journey passes against both development and production mock servers.
React Strict Mode aborts and restarts the citation effect in development, so
the simulated error routes remain active until each assertion completes.
A separate live synthetic workspace imported
`fixtures/p02a/02-ordering.md`, found Production Auth API, analyzed and
reanalyzed a change, opened a dependency citation, and deleted the test
document. It used the local API and worker with Neon and a separate live web
on port 3107; it did not automate the account sign-in flow. A subsequent
rerun encountered two indexing failures on Neon, then passed the same journey
against a disposable UTF-8 PostgreSQL database and local API on ports 55437
and 8001, with the live test web on 3109. The Neon failures remain unexplained.

```sh
npm --prefix apps/web run typecheck
npm --prefix apps/web run build:verify
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_layout.py --base http://127.0.0.1:3106 --task 6
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/p07b_impact.py mock --base http://127.0.0.1:3106
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/p07b_impact.py mock --base http://127.0.0.1:3108
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_workbench.py --base http://127.0.0.1:3106
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_hydration.py --base http://127.0.0.1:3106
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_theme.py --base http://127.0.0.1:3106
PYTHONPATH=tests/e2e uv run --isolated --no-project --with playwright==1.65.2 python /tmp/ui06_live_check.py
```

The live runner is a temporary local script and requires the shared runtime
signing key; it is not a reproducible repository test. No new placeholders or
contract changes. The existing `apps/web/AGENTS.md` and untracked resume note
remain outside the task commit.

Next: [UI-07 kickoff](feature-prompts/UI-07.md), after UI-06 completion.

### UI-07 — implemented and verified

Knowledge Health applies type and status changes immediately, cancels
superseded requests including initial loading, resets pagination, and exposes
retry after errors. The controls remain usable while loading. The mock P08b
journey passes including reviews, citations, pagination, and empty states. The
UI-07 layout and request-race check passed both themes at 390, 768, 1024, and
1440px, though its browser runner emitted a pending route-handler warning.
The isolated request-race check exited without that warning. Final workbench,
hydration, theme, and typecheck checks passed. A disposable local PostgreSQL
synthetic workspace passed source import, combined live filters, and source
deletion; live review mutation was not exercised. OpenAPI remains `0.1.0`.
No new placeholders or backend changes.

```sh
npm --prefix apps/web run typecheck
npm --prefix apps/web run build:verify
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_layout.py --base http://127.0.0.1:3106 --task 7
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/p08b_findings.py mock --base http://127.0.0.1:3106
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_workbench.py --base http://127.0.0.1:3106
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_hydration.py --base http://127.0.0.1:3106
PYTHONPATH=tests/e2e uv run --isolated --no-project --with playwright==1.65.2 python /tmp/ui07_live_check.py
```

The live runner is a temporary local script requiring a shared runtime signing
key, not a reproducible repository test. The existing untracked resume note and
`apps/web/AGENTS.md` were preserved. Proposed shared changelog entry: “UI-07
applies Knowledge Health filters immediately and cancels superseded requests.”

Next: [UI-08 kickoff](feature-prompts/UI-08.md).

### UI-08 — implemented and verified

Documents, WebDAV integration, and Indexing status have separate cards. The
two operational cards share the available row when space permits and stack on
smaller screens; status fills the row when WebDAV is absent. Intake remains
mounted across desk navigation. OpenAPI remains `0.1.0`.

Typecheck, isolated production build, the UI-08 layout runner in both themes
at 390, 768, 1024, and 1440px, P05 mock import journey, 24-file bulk import
recovery, workbench, hydration, and theme checks passed. The final grid
correction was followed by a new build, layout, hydration/theme, and live
check. A disposable local PostgreSQL workspace verified real synthetic import
across navigation, cleanup, permitted WebDAV and simulated denied WebDAV, and
desktop/mobile card geometry. WebDAV configuration and sync were not tested;
the dedicated live inventory lifecycle suite was not rerun. No new placeholders
or backend changes. Proposed shared changelog entry: “UI-08 separates document
inventory from WebDAV and indexing status while imports continue across desks.”

```sh
npm --prefix apps/web run typecheck
npm --prefix apps/web run build:verify
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_layout.py --base http://127.0.0.1:3106 --task 8
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/p05_workspace.py mock --base http://127.0.0.1:3106
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_bulk_import.py mock --base http://127.0.0.1:3106
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_workbench.py --base http://127.0.0.1:3106
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_hydration.py --base http://127.0.0.1:3106
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/ui08_hub_live.py
```

Next: [UI-09 kickoff](feature-prompts/UI-09.md). The existing untracked resume
note and `apps/web/AGENTS.md` were preserved.

### UI-01 — completed

UI-01 moves the bilingual brand and collapse control into the full-height desktop sidebar and dedicates the content-column utility bar to search, session controls, and theme switching.

Passed: `npm --prefix apps/web run typecheck`, `npm --prefix apps/web run build -- --webpack`, `uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_layout.py --base http://127.0.0.1:3106 --task 1`; rekha_workbench.py and rekha_theme.py against the same production mock build on port 3106.
Layout checks cover both themes at 390, 768, 1024, and 1440px.
Screenshots were reviewed under `/tmp/rekha-layout`. These are local Chromium
mock checks; production deployment and live permission/mutation checks are
not implied by this record. No new placeholders or contract requests.

Next: [UI-02 kickoff](feature-prompts/UI-02.md).
### UI-02 — completed

UI-02 centers document and form desks within 1280px, gives Graph and Impact the available width, and adds consistent descriptive page headers.

Passed: `npm --prefix apps/web run typecheck`, `npm --prefix apps/web run build -- --webpack`, `uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_layout.py --base http://127.0.0.1:3106 --task 2`; rekha_workbench.py and rekha_theme.py against the same production mock build on port 3106.
Layout checks cover both themes at 390, 768, 1024, and 1440px.
Screenshots were reviewed under `/tmp/rekha-layout`. These are local Chromium
mock checks; production deployment and live permission/mutation checks are
not implied by this record. No new placeholders or contract requests.

Next: [UI-03 kickoff](feature-prompts/UI-03.md).
### UI-03 — completed

UI-03 presents findings as KPI cards, gives indexing failures a bordered status card, and labels compact quick actions.

Passed: `npm --prefix apps/web run typecheck`, `npm --prefix apps/web run build -- --webpack`, `uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_layout.py --base http://127.0.0.1:3106 --task 3`; rekha_workbench.py against the same production mock build on port 3106.
Layout checks cover both themes at 390, 768, 1024, and 1440px.
Screenshots were reviewed under `/tmp/rekha-layout`. These are local Chromium
mock checks; production deployment and live permission/mutation checks are
not implied by this record. No new placeholders or contract requests.

Next: [UI-04 kickoff](feature-prompts/UI-04.md).

### UI-04 — completed

UI-04 keeps the search field flexible and shows match highlighting controls
beside completed search results. On phones, the choices stay together below
their label. Controls remain absent before submission, while loading, after
errors, and in Ask a question. Zero-match results retain the controls.

Passed against the same production mock build on port 3106:

```sh
npm --prefix apps/web run typecheck
npm --prefix apps/web run build -- --webpack
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_layout.py --base http://127.0.0.1:3106 --task 4
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/p05_workspace.py mock --base http://127.0.0.1:3106
```

Layout checks cover both themes at 390, 768, 1024, and 1440px.
Screenshots were reviewed under `/tmp/rekha-layout`. These are local Chromium
mock checks; production deployment and live permission/mutation checks are
not implied by this record. No new placeholders or contract requests.

The existing live preview remains at `http://localhost:3000/ask`; signed-out
requests redirect to login. Login and API schema checks returned HTTP 200.
The existing uncommitted `apps/web/AGENTS.md` change remains excluded.
No shared README/setup changes are required.

Next: [UI-05 kickoff](feature-prompts/UI-05.md), awaiting explicit user approval.

### UI-04 follow-up — development hydration

The live development log reproduced old/new shell and search-header markup
mismatches after production builds ran against the same `.next` tree. React
then attempted client recovery and warned about the layout's inline theme
script. A fresh development cache hydrated cleanly with that script unchanged.
The stale development cache was preserved locally, and the live server was
restarted with its existing Neon/signing configuration.

`build:verify` and `start:verify` now share `dist/verification`, selected by
the optional server-only `AIGNITE_NEXT_DIST_DIR` configuration. Normal build
and deployment commands retain `.next`. TypeScript excludes emitted `dist`
artifacts just as it excludes `.next`, preventing duplicate global route
declarations from separate builds. Strict checks remain enabled and
`skipLibCheck` remains false. The first concurrency run caught those duplicate
generated declarations; after configuring the output exclusion, it passed.

Verification commands and outcomes:

```sh
npm --prefix apps/web run typecheck
npm --prefix apps/web run build:verify
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_hydration.py --base http://127.0.0.1:3108 --build-during-run
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_hydration.py --base http://127.0.0.1:3106
```

The 3108 server used the documented mock dev command with
`AIGNITE_NEXT_DIST_DIR=dist/hydration-dev`; 3106 used the documented mock
`start:verify` command. Both runs checked all six desks in both themes,
full-page loads and reloads, search hydration, console and uncaught errors,
and the existing theme/persistence/pre-hydration regression. All passed.
The concurrency run left development serving while building, then repeated
the hydration checks without restarting it. A fresh browser also verified the
live 3000 login redirect and reload without console or hydration errors.
Authenticated live workspace flows were not automated in this follow-up.

OpenAPI remains `0.1.0`; no backend or source-content changes. Package and
browser instructions now describe isolated verification and recovery. Shared
setup instructions remain valid when build precedes server startup.
UI-05 still requires explicit user approval; its kickoff now uses the isolated
verification commands. No additional feature is started by this fix.


### UI-05 — completed

Knowledge Graph fills the available viewport with a dot-grid canvas. Up to
four starter entities come from the current workspace through
`GET /v1/entities?limit=4`, without a query. Search and chip selection open the
existing dynamically imported React Flow map automatically. Native collapsible
**Filters and relationship evidence** retains relationship/environment filters,
the keyboard-accessible list, and exact-version citations. Resize observation
refits the map when the sidebar or citation inspector changes its space.
Requests support retry and cancellation; expansion still refreshes prior
neighborhoods and stops at eight. The mock entity endpoint now honors `limit`.

Passed from the repository root against the isolated production mock on 3106:

```sh
npm --prefix apps/web run typecheck
npm --prefix apps/web run build:verify
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_layout.py --base http://127.0.0.1:3106 --task 5
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_workbench.py --base http://127.0.0.1:3106 --screenshots /tmp/ui05-workbench
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_hydration.py --base http://127.0.0.1:3106
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_theme.py --base http://127.0.0.1:3106
```

The layout runner passed both themes at 390, 768, 1024, and 1440px. Screenshots
under `/tmp/rekha-layout` were reviewed. Checks include starter request shape,
automatic map display, keyboard details/citation focus return, filters without
new requests, sidebar/viewport resize, empty/error/retry states, late starter
responses, unmount during loading, revoked-root removal, and the eight-root
expansion budget. No horizontal overflow, browser console errors, or uncaught
errors occurred in the layout scenarios. Hydration checks also exercise the
dynamically loaded map in both themes. Modern Web Guidance informed dynamic
viewport sizing, intrinsic layout, and scrollable controls.

The real API and worker used the existing private Neon configuration, following
`neon-setup.md`. A private runtime signing key was loaded into the API, worker,
and web without adding credentials to Git. The authenticated development
preview remains at `http://localhost:3000/knowledge-graph`, with sign-in at
`http://localhost:3000/login`; signed-out requests redirect to login and the
login page/API schema returned HTTP 200. A separate production live web on
3107 used demo credential login for the synthetic check:

```sh
uv run --isolated --no-project --with playwright==1.65.2 --env-file /tmp/rekha-ui-live.env python tests/e2e/ui05_graph_live.py --base http://127.0.0.1:3107
```

That runner passed real intake/worker indexing of
`fixtures/p02a/02-ordering.md`, permitted starter entities, entity search,
automatic graph rendering, exact passage/version citation, isolation from a
second fresh account namespace, and deletion followed by an empty graph.
Screenshots are in `/tmp/ui05-live`. It refreshes supported 60-second signed
credentials in memory and does not automate Neon sign-in. Earlier attempts
exposed test-selector mistakes and one failed ingestion before the successful
full run; these are not claimed as passes. Cleanup of interrupted synthetic
imports used the normal document-delete API. This verifies local synthetic
behavior, not deployed production or existing private-account data. The full
P02 live graph suite was not rerun.

Root README and package/browser setup instructions were reviewed; the package
and browser guides now describe the canvas flow and synthetic live journey.
OpenAPI remains `0.1.0`, with no backend, contract, or dependency changes.
No new placeholders or cross-scope requests beyond the authorized
`CHANGELOG.md` integration step. Existing `apps/web/AGENTS.md` and the
pre-existing untracked resume document remain excluded from the task commit.

Ownership verification: `python3 scripts/check_ownership.py --owner
ashin-product --base HEAD --worktree` flags only `CHANGELOG.md`, the separately
authorized integration step. Checking all other changed/untracked paths with
the same script's `owners()` mapping passes the product allowlist; checking
`CHANGELOG.md` separately confirms integration ownership. `git diff --check`
and final typecheck pass. The upstream fetch succeeded, and neither the
tracking branch nor `origin/main` had commits missing from HEAD.

Next: [UI-06 kickoff](feature-prompts/UI-06.md), awaiting explicit user approval.

## Workspace cloud AI

Ask Rekha now shows configured answer routing and semantic-search readiness,
and provides local setup guidance. A live browser check exercised the
rule-based route and guidance through the API and workspace proxy. A status
of ready does not establish full embedding coverage. Live local-model and
real-model vector readiness checks remain open.

The status panel now uses plain-language summaries, with administrator setup
guides available in a separate disclosure.

Ask Rekha evidence selection and Knowledge Hub document highlights use Groq
by default on an enabled deployment, with paid Gemini as a fallback for
authenticated workspaces. A fresh Neon Auth account on the configured live
database imported synthetic evidence and opened exact-version citations in
both workflows without configuring personal keys.

The live provider comparison passed 24 of 28 P10 questions and all eight
expected abstentions. All 22 citations resolved with zero unsupported
claims or permission leaks. Impact Studio and Knowledge Health explanations
remain future work. [Provider setup and verification](../backend/workspace-gemini.md#combined-deployment-verification)

# Changelog

## Unreleased

### Added

- Show answer routing and semantic-search readiness with local model setup guidance.

### Fixed

- Simplify AI and search status guidance for nontechnical users.
- Allow more time for local AI to process larger source contexts.

- Restore production deployment after the GitHub repository rename to
  `rekha` and update the runbook to use the current OIDC subject and Git remote.

- Use close icons in dialogs and indicate truncated document version IDs.

- UI-08 separates document inventory from WebDAV and indexing status while
  imports continue across desks.

- UI-07 applies Knowledge Health filters immediately and cancels superseded requests.

- UI-06 keeps Impact Studio configuration visible alongside results and
  supports reanalysis in a responsive split workspace.

- UI-04 expands source search and shows match highlighting controls beside
  completed search results. Isolated verification builds keep a running
  development preview's server and client output consistent.

- UI-03 presents findings as KPI cards, gives indexing failures a bordered status card, and labels compact quick actions.

- UI-02 centers document and form desks within 1280px, gives Graph and Impact the available width, and adds consistent descriptive page headers.

- UI-01 moves the bilingual brand and collapse control into the full-height desktop sidebar and dedicates the content-column utility bar to search, session controls, and theme switching.

- KH-03 makes document actions compact and confirms deletion in a modal,
  keeping inventory row heights stable during cancellation, deletion, and errors.

- KH-02 reduces inventory noise with short copyable version IDs, relative
  timestamps with exact-time tooltips, and a compact header refresh control.

- Made document replacement and deletion actions easier to identify.

- Improved text selection visibility in light and dark modes.

- Balance bulk imports in Knowledge Hub and automatically retry temporary
  job status failures while preserving per-file progress.

- Open a personal workspace immediately after Neon signup or sign-in.
  Browser checks with two accounts verified private upload, indexing, search,
  and citation access.

- VEC-05 keeps embedding indexing moving when a document produces no model
  tokens and enforces graph traversal limits after access revocation.

### Added

- Add cited Ask Rekha answers and Knowledge Hub highlights using deployment
  Groq with paid Gemini fallback, plus encrypted Gemini key pools for personal
  workspaces.

- Added a Knowledge Hub action to clear imported documents in bulk after
  confirmation.

- UI-05 gives Knowledge Graph a viewport-filling canvas, permitted starter
  entities, automatic map display, and collapsible filters and source evidence.

- KH-01 promotes Knowledge Hub imports to a header action with a drag-and-drop
  modal, replacement support, and persistent indexing progress.

- Verified each synthetic company sample independently and made the browser
  check require an explicit dataset selection.

- Documented separate synthetic sample datasets and manual upload steps for
  application testing.

- Separated the synthetic company datasets into clearly named upload files,
  preserving source provenance for 135 records.

- Prepared an attributed synthetic company test dataset spanning nine
  EnterpriseRAG source types and 32 Solstice tables.

- COMPANY-DATA-IMPORT: verified all 108 prepared files through live Knowledge
  Hub import and opened representative citations from both datasets; broader
  provenance and relationship review remains open.

- Added word and exact-phrase highlighting for search passages, with
  highlighting updated without another search.

- Documented the mock preview and live local setup with screenshots of Impact
  Studio, Knowledge Graph, and the citation inspector.

- Redesigned Rekha into six desks with direct URLs, global search, and a
  responsive evidence inspector. Added private saved conversations, ownership
  gaps, document inventory, and WebDAV administration.

- Added GitHub CI for the web, API, worker, and OpenAPI examples, plus
  a production deployment workflow that checks the tested revision and
  supports rollback to the prior application release.

- Added email and password signup and sign-in through Neon Managed Better Auth.
  The workspace resolves source access on the server. Browser checks verified
  signup without OTP, session restoration, and sign-out on the testing branch,
  plus source access denials with a local fixture.

- R8 qualifies opt-in focused lexical search. Complete recall@10 improved
  from 32/35 to 35/35 on frozen development cases. Both arms passed 7/7
  on the reserved ranking split without citation or permission failures.

- R9 qualifies the cited change brief with both Auth conflict passages and
  freshness findings tied to cited active versions. Milestone 4 went live
  on EC2 as `m4-8c438e8a` with focused ranking enabled. Production smoke
  checks passed for both personas, exact active citations, and masked
  restricted evidence.

- R7 adds optional local model proposals for graph relationships. Engineering
  reviews each cited support before it contributes to impact analysis. On six
  synthetic documents the model proposed two valid supports for one new
  dependency. Browser checks covered acceptance, rejection, access revocation,
  and removal of the final supporting source.

- R6 synchronizes a read-only WebDAV Markdown collection. Independent
  Engineering and Support accounts govern access to cited passages and
  dependency paths. Live browser checks verified content replacement,
  permission-only grant and revocation, restart, and deletion reconciliation.

- Closed Milestone 1 with verified R1 and R2 browser acceptance. Expanded
  Change Brief checks for map and list selection, displayed scope, and zero
  extra workspace requests before selection. Mock and live P07b passed.

- R5 added the related-work API for cited tickets, decisions, and catalog API
  relationships. Migration 008 backfills active sources. HTTP acceptance
  verified exact citations, scoped visibility, pagination, lifecycle, and
  that associations add zero dependency paths. All 61 contract examples
  passed. The web workspace now opens all four citation types. Mock and live
  browser checks passed, including live grant revocation, stale pagination,
  replacement, and deletion. This closes Milestone 2.

- R4 added versioned import of a synthetic Backstage catalog snapshot, with
  scoped entity identities, exact dependency and owner citations, and
  document grants. All nine catalog scenarios passed against PostgreSQL
  with a live API and worker. The workspace now accepts YAML snapshots and
  filters Backstage sources. Mock and live browser checks passed for exact
  field citations, with grants, replacement, and deletion verified live.

- R3 added an optional source-origin filter to the search API. Lexical,
  vector, and graph ranking apply the filter to authorized active versions
  before ranking limits. API checks passed with offline MiniLM and pgvector,
  including exact citations and Support grant revocation. The web selector
  passed mock and live P05 checks for filtering, clearing, exact citations,
  and Engineering and Support visibility.

- R2 added source search from all three abstention states, with the submitted
  question restored for editing, source origin labels, and exact citations.
  Mock and live P05 browser checks passed, including Engineering and Support
  visibility on the live API.

- R1 added the Change Brief to Trace impact, with affected systems, documented
  owners, exact source passages, and an expandable dependency map. Mock browser
  checks and live Engineering and Support impact checks passed.

- Added the post-P10 development roadmap for research-backed workbench,
  evidence, connector, and model assistance features, with verification gates.

- Added opt-in Google sign-in and sign-out through Neon Managed Better Auth.
  Verified the real Google redirect and exercised session guards and source
  import in a simulated browser run. Company consent verification remains open.

- Added an EC2 startup script that verifies Rekha's services and enables
  automatic deployment from GitHub main, with release rollback on startup failure.

- VEC-05 qualified offline hybrid retrieval: 95 backend tests passed with real
  MiniLM/pgvector, 77 passed without pgvector (18 expected skips), and the live
  browser upload/search/citation/permission/deletion journey passed. Reusing
  containing chunks for graph votes prevents duplicate-proof false abstentions.

- VEC-04 added bounded permission-scoped graph evidence to hybrid RRF, with
  per-environment traversal and exact citations. Targeted graph/hybrid checks
  cover hidden aliases, revocation, expired/rejected edges and fallback.

- VEC-03 added permission-scoped cosine retrieval and RRF across keyword,
  trigram and local semantic rankings, with exact citations and lexical fallback.
  Twenty-two hybrid/retrieval tests passed against disposable pgvector.

- VEC-02 added optional CPU-only local embeddings, immutable model fingerprints,
  retryable worker indexing and resumable backfill. Eighteen synthetic embedding,
  ingestion and lifecycle tests passed; real-model qualification follows.

- VEC-01 added optional pgvector storage for 384-dimensional chunk embeddings,
  cascading cleanup and local semantic-search settings. Passed 19 config,
  migration and retrieval tests without pgvector and 20 with pgvector.

- Added opt-in Groq model answering with environment-based credentials and
  strict structured output. A synthetic provider call passed; G1 and G4
  evaluation remains open.
- Added Neon PostgreSQL startup and migration commands with a verified
  synthetic ingestion, search, and browser citation smoke test. The full
  Neon seed remains unverified after request timeouts.
- P10 added opt-in retrieval-only and graph-assisted local model answering
  with exact citation and abstention checks. Both modes passed all ten G1
  browser questions. The retrieval-only candidate passed independent G4
  trust checks with 6/6 strict abstentions and 26 calls with provider token
  counts.
- P10/G4 added a reproducible evaluation and refreshed six reserved cases.
  G4 passed on integrated candidate `cb4a51b` with 48/48 on the original
  regression and 44/48 on the refreshed split, including 12/16 on holdout.
- P09b added live source deletion and scoped cleanup status. Live browser
  checks passed for persona switching, source replacement, and deletion
  across search, answers, impact, and findings.
- P09a: Added immediate tombstoning, permission-scoped deletion jobs and retryable cleanup.
- P08b added documentation findings with exact conflict passages, freshness
  rules and human reviews. The live browser detected all three development
  conflicts with zero of three decoys flagged and verified review persistence.
- P08a (Theertha, `d03a84b`) added permission-scoped conflict, freshness,
  and edge-review findings with auditable human reviews. All 29
  PostgreSQL-backed API tests passed.
- P07b added entity lookup and direct and indirect impact paths with exact
  hop and owner evidence, cutoff and no-path states. All three live P02
  impact journeys passed.
- P07a added bounded reverse dependency impact paths with active visible
  evidence, scoped owners, and cutoff reporting. All five P02 development
  impact cases passed via PostgreSQL-backed HTTP tests.
- P06 added permission-scoped entity search and typed graphs with
  exact-version evidence and per-assertion invalidation. All 22 PostgreSQL
  HTTP tests passed.
- P05 added source intake, search, cited answers, and exact-version citation
  inspection. Live G1 passed all ten development cases.
- P04 added permission-scoped full-text and trigram search, direct and
  cross-source cited answers, and exact active-version evidence lookup.
  All ten P02 development smoke questions passed via HTTP on PostgreSQL.
- P03 added durable Markdown, text, and JSON export ingestion, retry-safe
  source versions, and permission-scoped job status. Seven PostgreSQL-backed
  HTTP integration tests passed.
- P02 added 56 synthetic source versions and 48 gold cases, including 16
  reserved holdout cases. Evidence, graph, split, and ownership checks passed.
- P01 froze OpenAPI 0.1.0 for 11 operations and added 47 validated synthetic
  payloads. Contract checks and generated TypeScript declarations passed.
- Scaffolded the Next.js web and FastAPI environments, with an OpenAPI
  placeholder, setup instructions, research archive, roadmap and backlog.
- Added ownership rules for Ashin and Theertha, a local ownership checker,
  and coding-agent kickoff and feature handoff instructions.
- Added a repository rule to commit only completed, verified work and record
  it in this changelog before committing.
- Added a shared skill lockfile and setup instructions so both teammates can
  install the same four project skills.
- Added upstream checks before edits and commits to catch overlapping changes
  and protect work in progress.

### Changed

- Made Ashin the sole owner and approver for product, backend, and integration
  in the ownership guide.

- Closed P10/G5 for the frozen candidate after two clean automated boots,
  two timed live browser walkthroughs, passing G1 and G4 checks, a matched
  model comparison, and latency and provider token measurements on 26 calls.

- Refined the Rekha workbench with responsive navigation and a persistent
  light and dark theme. Browser checks covered system preference, persistence,
  contrast and the 390px, 768px and 1440px layouts.
- Redesigned the Rekha workbench with four responsive desks, an interactive
  dependency graph, and a shared exact-source evidence drawer. Mock and live
  browser acceptance checks passed.
- Prevented generated Next.js development and production route types from
  conflicting during typechecking.
- P10 closed G2 and G3 on `a94152d`. Live checks verified 29/29 relevant
  source versions in the top five, 8/8 supported browser impact hops,
  all three required impact fixtures, and both passages for all four
  conflicts with zero of four decoys flagged.
- Require README and relevant project documentation updates before feature
  handoff.
- Updated the roadmap with verified progress through P07b, remaining G2
  measurements, and the P08a/P08b handoffs.

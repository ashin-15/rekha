# Browser acceptance journeys

P05 uses Chromium and the approved OpenAPI `0.1.0` contract. From the
repository root, install and build the web package.

```sh
npm --prefix apps/web ci
npm --prefix apps/web run build
```

The runner uses `chromium` from PATH if available. Alternatively, install
the matching Playwright browser.

```sh
uv run --isolated --no-project --with playwright==1.65.2 playwright install chromium
```

## Mock workspace

Start the production-mode mock server from the repository root.

```sh
(cd apps/web && AIGNITE_MODE=mock node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3105)
```

Run the browser journey in a second terminal.

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/p05_workspace.py mock
```

The browser checks single and batch drops, the multi-file picker, per-file
progress and errors, duplicate source keys, size and format validation,
job completion and partial failures, automatic recovery after a poll error, empty and
pending search, grounded answers and abstention, exact-version citations,
permission-safe errors, keyboard focus, and the narrow layout. Add
`--screenshot /tmp/p05-citation.png` to capture citation and mobile views.
It also checks literal search highlights across multiple passages, switching
between each word and the exact phrase, and preserving the submitted query.

The R2 checks use a 390-pixel viewport. They hold the answer request open
while the user edits the question, then verify that **Search source passages**
restores the submitted text and focuses Search. The mock supplies insufficient
evidence. The browser runner supplies conflicting evidence and scope required
responses. It checks explicit submission, source origin, exact citation and
focus return, and empty search results.

The R3 mock journey uses a keyboard to select Markdown upload at 390 pixels,
checks that an explicit submission sends the selected origin, and opens the
exact citation. It checks empty results for the other four origins,
restoration of results when the field is omitted, invalid filter responses,
and the absence of the selector in Ask a question. The screenshot option
also captures the filtered Search view.

Run the Rekha workbench check against the same production-mode mock server.
It covers direct desk URLs and browser history, navigation during indexing,
ownership-gap drill-down, graph expansion, keyboard selection, and citation
focus return. The journey runs in both themes at 390, 768, and 1440 pixels.

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/rekha_workbench.py --base http://127.0.0.1:3105 \
  --screenshots /tmp/rekha-workbench
```

The theme check uses the same server and verifies the dark default,
persistence before hydration, reduced motion, keyboard operation, and
contrast for both token sets.

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/rekha_theme.py --base http://127.0.0.1:3105
```

## UI layout tasks

If a development preview is running, build with
`npm --prefix apps/web run build:verify` and start a separate production mock
server with `AIGNITE_MODE=mock NEON_AUTH_BASE_URL= NEON_AUTH_COOKIE_SECRET=
AIGNITE_GOOGLE_LOGIN=0 npm --prefix apps/web run start:verify -- --hostname
127.0.0.1 --port 3106`. Both commands use `dist/verification`. Keep the
default `.next` directory reserved for the running development server.
Run the layout assertions for the completed task (UI-01 is `--task 1`):

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/rekha_layout.py --base http://127.0.0.1:3106 --task 1
```

The runner checks both themes at 390, 768, 1024, and 1440px and saves
screenshots under `/tmp/rekha-layout`. Shell checks cover desktop brand
placement, collapse/expand, mobile navigation, global-search focus, history,
and horizontal overflow. Run the existing workbench and theme checks for
shell changes. The product roadmap records verification per completed task.
UI-04 (`--task 4`) also checks that match highlighting appears only after a
completed search, aligns beside the results heading on desktop and below it
on phones, remains keyboard-operable, and adds no search requests when toggled.
It covers loading, zero matches, failures, and switching to Ask a question.
Run `p05_workspace.py mock` for the full search, answer, highlight, and citation
regression against the same production mock server.


UI-05 (`--task 5`) checks the viewport-filling Knowledge Graph, up to four
permission-scoped starter entities without a search query, automatic map
visibility, keyboard-operated details, filters, exact citations, resizing,
empty/error/retry states, cancellation, root revocation, and the eight-expanded-
neighborhood limit. The existing workbench and live graph journeys now open
**Filters and relationship evidence** to use the relationship list.

For a real API check without modifying existing accounts, start the API and
worker using the Neon setup guide, with the same private
`AIGNITE_WORKSPACE_SIGNING_SECRET` available to the runner. Start a separate
live web server with demo credential login and Neon Auth settings omitted:

```sh
AIGNITE_MODE=live AIGNITE_DEMO_CREDENTIAL_LOGIN=1 AIGNITE_API_BASE_URL=http://127.0.0.1:8000 \
  NEON_AUTH_BASE_URL= NEON_AUTH_COOKIE_SECRET= AIGNITE_GOOGLE_LOGIN=0 \
  npm --prefix apps/web run start:verify -- --hostname 127.0.0.1 --port 3107
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/ui05_graph_live.py --base http://127.0.0.1:3107
```

The runner generates two fresh account namespaces and refreshes their signed
60-second credentials in memory for browser requests. It imports only the
synthetic `fixtures/p02a/02-ordering.md`, verifies starters, search, map, exact
citation, and account isolation, then deletes the imported source through
Knowledge Hub and checks that graph entities disappear. It does not exercise
Neon sign-in or change existing account sources. Screenshots go to
`/tmp/ui05-live`. If interrupted, finish cleanup only for that run's synthetic
source. Keep signing keys and runtime environment files out of Git.

## Development hydration

Run a separate mock development server to check full-page loads and reloads,
both themes, all six desks, UI-04 search hydration, and browser console errors:

```sh
AIGNITE_MODE=mock AIGNITE_NEXT_DIST_DIR=dist/hydration-dev \
  NEON_AUTH_BASE_URL= NEON_AUTH_COOKIE_SECRET= AIGNITE_GOOGLE_LOGIN=0 \
  npm --prefix apps/web run dev -- --hostname 127.0.0.1 --port 3108
```

In another terminal, leave that server running and run:

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/rekha_hydration.py --base http://127.0.0.1:3108 --build-during-run
```

The runner builds through `build:verify`, reloads the still-running dev server,
and fails on console errors or uncaught browser errors. It also runs the
existing pre-hydration theme and persistence checks. Omit `--build-during-run`
to check an existing development or production mock server without building.

## Bulk import backpressure

For the UI-08 card layout and live import-continuity check, use a disposable
API database and worker with shared private source storage, and start a live
demo-credential web on port 3109. Set the same
`AIGNITE_WORKSPACE_SIGNING_SECRET` for the API, web, and test. Then run:

```sh
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/ui08_hub_live.py
```

The check creates a fresh synthetic workspace, imports one fixture, navigates
away and back during indexing, and deletes the document. It also checks the
permitted and denied WebDAV layouts. It does not configure or sync a connector.

Run the simulated failure cases against the mock workspace. The browser
submits 24 files, holds status requests open to check the queue limits, and
verifies recovery after throttling, temporary unavailability, and connection
loss. It also checks that an upload with unknown acceptance is sent once.

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/rekha_bulk_import.py mock --base http://127.0.0.1:3105
```

Run the same script with `live` and the live workspace URL to import 100
synthetic files through a disposable API, indexing worker, and PostgreSQL
database. Set `AIGNITE_ENGINEERING_CREDENTIAL` to the synthetic engineering
credential. The runner checks completion, measures peak request concurrency,
searches for three imported files, and verifies that disconnect stops retries.

## Live document inventory

For isolated manual sample datasets and a browser check that imports one
explicitly selected dataset, see the [company sample guide](../../fixtures/company-data/README.md)
and [verification record](../../fixtures/company-data/VERIFICATION.md#separate-sample-verification).

With a disposable database, API, and indexing worker running, point a live
workspace with demo credential login enabled at the API. Set the synthetic
engineering credential in the browser runner's environment, then run:

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/rekha_inventory.py --base http://127.0.0.1:3152
```

The test checks import-modal validation, Escape dismissal and focus return,
imports a unique document, replaces it from Knowledge Hub, checks
that the active version changes, and deletes the test document. It also verifies
full-ID copying and its manual fallback, timestamp aging and keyboard tooltips,
refresh failure and recovery, compact actions, fixed row heights through delete
confirmation and errors, Cancel/Escape, pending guards, focus after deletion,
and the mobile inventory layout with larger touch targets. Run `tests/e2e/rekha_conversations.py` with
the same arguments and environment to verify saved answers across reloads
and redaction after deleting the supporting source.

## Live WebDAV administration

Use the disposable R6 provider fixture and a demo-credential workspace with
the API and worker configured for WebDAV administration. Set both synthetic
workspace persona credentials in the browser runner's environment. Pass the
fixture directory created by `r6_webdav_fixture.py init`:

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/rekha_webdav_admin.py --base http://127.0.0.1:3152 \
  --provider /tmp/path-to-private-fixture
```

The browser configures and tests the connection, runs a sync, verifies the
indexed inventory, and checks that Support only sees its allowed documents.

## Live G1

Use an API with the R3 search filter and a running worker with migrations
applied to an empty, disposable PostgreSQL database. Use the same
`DATABASE_URL` as the API. Follow the [backend setup](../../docs/backend/README.md)
to start both processes.
Set `AIGNITE_E2E_ENGINEERING_CREDENTIAL` and
`AIGNITE_E2E_SUPPORT_CREDENTIAL` to the credentials provisioned by that
API. From the repository root, seed P02 through the real intake route
and assign Support grants from the manifest.

```sh
uv run --isolated --no-project --with 'httpx>=0.28,<1' --with 'psycopg[binary]>=3.2,<4' \
  python tests/e2e/p05_seed.py --api-base http://127.0.0.1:8000
```

Start the web application in live mode with `AIGNITE_API_BASE_URL` pointed
at that API. Leave the Neon Auth settings unset for the synthetic persona run.

```sh
(cd apps/web && AIGNITE_MODE=live AIGNITE_DEMO_CREDENTIAL_LOGIN=1 AIGNITE_API_BASE_URL=http://127.0.0.1:8000 \
  node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3000)
```

Run the browser journey against the web origin in a second terminal.

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/p05_workspace.py live --base http://127.0.0.1:3000
```

Run `tests/e2e/rekha_graph.py` with the same `--base` and synthetic
Engineering credential to verify live entity lookup, relationship expansion,
and exact source citations from Knowledge Graph.

The runner imports Markdown and JSON, polls both jobs, searches for the
Ordering passage, runs the ten development-only G1 smoke questions, opens
each displayed search and answer citation, and checks abstention and cited
source versions against the gold hashes. It compares the errors Support
receives for a known restricted citation and an unknown citation. Grade
claim wording and complete the broader permission suite separately.
The R2 checks also use the P02 development corpus to exercise all three
abstentions through the API. Engineering opens a seeded Ledger citation.
After switching to Support, the same search has no hits, and an Ordering
search through the abstention action opens a granted passage.
The R3 checks filter the same Ledger search to Markdown under both personas.
Engineering opens the exact citation and clears the filter. Support sees
an empty result without the restricted title, receives the same citation
error for restricted and unknown IDs, and opens an allowed Ordering
citation under the same Markdown filter.
For the scaffold only, use `scaffold` with the same live-mode web setup to
verify its safe missing-search state.

### R4 catalog browser acceptance

Use the mock and live web servers above with a build that includes the R4
consumer. In live mode, use a disposable database with migration 007 applied
and a running worker. Export the test credentials and `DATABASE_URL` for
the live runner, which updates grants for the synthetic snapshot.

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/r4_catalog.py mock --base http://127.0.0.1:3105
uv run --isolated --no-project --with playwright==1.65.2 --with 'psycopg[binary]==3.3.9' \
  python tests/e2e/r4_catalog.py live --base http://127.0.0.1:3000
```

Both modes import the synthetic YAML example, filter to Backstage sources,
and open the original dependency and ownership scalars with their exact
field paths and version IDs. The live runner also checks Support before
grant, after grant, and after revocation, replaces the snapshot through the
`.yml` upload path, checks that old citations return `404`, then deletes the
replacement through the citation drawer. Use a fresh disposable snapshot
for the live journey.

### R5 related-work browser acceptance

Use the same mock and live production build. The live API needs migration
008 and a separate worker. Run R5 in a fresh disposable workspace with
`DATABASE_URL` and both test credentials exported as above.

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/r5_related_work.py mock --base http://127.0.0.1:3105
uv run --isolated --no-project --with playwright==1.65.2 --with 'psycopg[binary]==3.3.9' \
  python tests/e2e/r5_related_work.py live --base http://127.0.0.1:3000
```

Both modes verify on-demand loading, keyboard pagination and focus,
empty results, four exact declaration citations and reverse API direction.
The live runner imports the synthetic catalog, ticket and decision examples
through Sources. It verifies permissions and masked roots, stale-cursor
recovery, active citation invalidation, and removal of replaced or deleted
context. An API relationship yields no operational path, and the explicit
catalog dependency still traverses from Identity to Checkout. Add
`--screenshot /tmp/rekha-related-work.png` to capture the related-work panel.

### R6 WebDAV connector browser acceptance

Use a fresh disposable PostgreSQL database with `pg_trgm`, migration 009,
private source storage, and both persona credentials from Live G1. Build
and start the web app in live mode. Start the API on port 8000 with the
same database, storage, and credentials. The runner starts the ingestion
worker and connector itself to control the restart and reconciliation checks.
Use `AIGNITE_SEMANTIC_ENABLED=false` for the lexical pilot measurements.

From the repository root, start the real loopback WsgiDAV fixture in a
separate terminal. Both temporary directories stay outside the repository.

```sh
R6_DAV_ROOT=$(mktemp -d)
R6_DAV_VENV=$(mktemp -d)
uv venv "$R6_DAV_VENV"
uv pip install --python "$R6_DAV_VENV/bin/python" 'WsgiDAV==4.4.1' 'cheroot==11.1.2'
python3 tests/e2e/r6_webdav_fixture.py --root "$R6_DAV_ROOT" init --port 18761
printf '%s\n' "$R6_DAV_ROOT"
"$R6_DAV_VENV/bin/python" tests/e2e/r6_webdav_fixture.py --root "$R6_DAV_ROOT" serve
```

In the runner terminal, set `R6_DAV_ROOT` to the path printed above and
export the connector credentials from the private fixture file. Use a
fresh database and fixture for each run.

```sh
set -a
. "$R6_DAV_ROOT/connector.env"
set +a
(cd services/api && uv sync --locked)
uv run --isolated --no-project --with playwright==1.65.2 --with 'psycopg[binary]==3.3.9' \
  python tests/e2e/r6_connector.py --base http://127.0.0.1:3000 \
  --api-base http://127.0.0.1:8000 --api-dir "$PWD/services/api" \
  --api-python "$PWD/services/api/.venv/bin/python" --fixture-root "$R6_DAV_ROOT"
```

The runner opens independent Chromium sessions for Engineering and Support.
It checks Search with the Markdown filter, exact search and graph-path
citations, entity lookup, the rendered dependency map, and masked
retrieval of known citation and graph IDs.
It edits the source, changes only the Support grant, interrupts the
connector with a replacement queued and the worker stopped, replays that
pending change, restarts the worker, and verifies that a fresh poll
reconciles a provider deletion made while the connector is offline.

The runner reports content and permission lag separately. Content edit
lag starts when the fixture commits the file edit and ends when Search
first renders the new passage. Grant and revocation lag start when the
fixture commits the ACL change and end when Search first renders the
newly allowed passage or the empty result. Each mutation triggers a poll
immediately. These loopback measurements include process launch, provider
requests, database work, applicable indexing, and browser observation.
A scheduled deployment additionally incurs wait time until its next poll.

### R7 reviewed edge proposal browser acceptance

Use two fresh disposable PostgreSQL databases with `pg_trgm` and migration
010, separate private source directories, and the Engineering and Support
credentials from Live G1. Build and start the live web app and API as
above, pointing them at the selected database. The runner starts each
`p03.worker --once` itself. Use `AIGNITE_SEMANTIC_ENABLED=false` for both
modes and leave any background workers for these databases stopped.

Run baseline with `AIGNITE_EDGE_PROPOSALS_ENABLED=false`. For the candidate,
start Ollama with `qwen2.5:3b` available and set the proposal environment in
the runner shell. Use the same provider revision and options recorded in the
[backend documentation](../../docs/backend/README.md).

```sh
# Set mode to baseline first, and candidate on a fresh workspace for the second run.
R7_MODE=baseline
export AIGNITE_EDGE_PROPOSALS_ENABLED=false
# Candidate only:
# export AIGNITE_EDGE_PROPOSALS_ENABLED=true
# export AIGNITE_EDGE_PROPOSALS_OLLAMA_URL=http://127.0.0.1:11436
# export AIGNITE_EDGE_PROPOSALS_MODEL=qwen2.5:3b
uv run --isolated --no-project --with playwright==1.65.2 --with 'psycopg[binary]==3.3.9' \
  python tests/e2e/r7_proposals.py "$R7_MODE" --base http://127.0.0.1:3000 \
  --api-dir "$PWD/services/api" --api-python "$PWD/services/api/.venv/bin/python" \
  --output "/tmp/r7-$R7_MODE.json"
```

The runner uses the [frozen development sample](../../fixtures/r7/README.md).
It reports per-source worker invocation wall time, provider-reported token
counts, and the grade of each distinct visible proposal. The candidate
scenario checks the actual Findings review controls and exact citations,
then exercises acceptance and rejection, duplicate support, grant changes,
version replacement, and deletion. It writes grading and telemetry before
checking lifecycle requirements so evidence remains available if that
scenario fails. The review decisions are scripted from the labels.

### P04 baseline result

Against backend commit `f7df371`, the browser reimported the Markdown and
JSON fixtures in a disposable PostgreSQL workspace seeded with 56 source
versions and 38 Support grants. Both jobs completed. Ordering search
returned the expected passage, and all 10 search and six answer citation
dialogs opened. Eight of ten question outcomes matched. P02-X01 (Auth
cutover to invoice visibility) and P02-X03 (invoice escalation and customer
response) returned `insufficient_evidence` where the gold cases expect
cited cross-source answers. The runner exited with both case IDs, and G1
remains open.

### P04 cross-source follow-up

P04 commit `fcde98f` passed the live browser run against a fresh,
disposable PostgreSQL database. Both fixture imports completed. All 10
development cases matched, including the expected source hashes for
answered questions and both abstentions. The browser opened 10 search
citations and 11 answer citations. Support received indistinguishable
errors for a restricted and an unknown citation, excluding the request ID.

## P07b impact analysis

After building the web package, run the synthetic impact journey.

```sh
AIGNITE_MODE=mock python3 .agents/skills/webapp-testing/scripts/with_server.py \
  --server 'cd apps/web && exec node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3107' \
  --port 3107 -- uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/p07b_impact.py mock
```

The runner checks entity search, direct and indirect paths in traversal
order, exact-version dependency and owner evidence, depth cutoff, no-path
results, unavailable evidence, and keyboard and narrow-viewport behavior.

For live acceptance, start P06 and P07a with the API and ingestion worker.
Apply the current migrations to disposable PostgreSQL before running
`p05_seed.py` as described under Live G1. Start the web application in live
mode and set `AIGNITE_E2E_ENGINEERING_CREDENTIAL` for the browser runner.

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/p07b_impact.py live --base http://127.0.0.1:3000
```

The live runner selects roots through the visible entity search and checks
P02-I01 through P02-I03 against the development gold paths. It compares
environment-scoped entity names and uses IDs returned by the API for
requests and evidence resolution.

The live browser run passed all three development cases and opened eight
hop citations after ingesting 56 source versions and assigning 38 Support
grants in disposable PostgreSQL.

The mock journey also checks one affected-system row per entity, shortest
distance, distinct returned path prefixes, missing owners, and unavailable
inline evidence. It checks that rendering the summary adds no workspace
requests and that the list and map can select and clear the same paths.
Both modes check the displayed change, environment, effective time, and
coverage caveat. With `AIGNITE_E2E_SUPPORT_CREDENTIAL` set, the live journey
also compares the Auth scenario between Engineering and Support, checks
that restricted systems stay out of the summary, and opens a visible Support
passage.

## P08b documentation findings

Build the web package and then run the mock journey from the repository root.

```sh
AIGNITE_MODE=mock python3 .agents/skills/webapp-testing/scripts/with_server.py \
  --server 'cd apps/web && exec node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3108' \
  --port 3108 -- uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/p08b_findings.py mock
```

The journey checks automatic type and status filters, cursor pagination, comparison
and exact citations, freshness and edge evidence, simulated missing evidence
and 404, keyboard interaction, the narrow viewport, and mock review state
after reload. Pass `--screenshot /tmp/p08b-findings.png` to capture the
320-pixel comparison.

For live acceptance, start the P08a API and worker with migration 004
applied to disposable PostgreSQL. Seed the corpus and Support grants using
`p05_seed.py` as described under Live G1. Set both E2E credentials and
start the web application in live mode. Use a freshly seeded database for
each run because the browser records final decisions.

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/p08b_findings.py live --base http://127.0.0.1:3000
```

The live journey compares the displayed quotes to the P02 development
case pairs, checks both freshness rules, verifies review denial for Support,
and checks accepted and rejected findings after refresh. It exercises a
concurrent review through the real web proxy and handles the resulting 409.
The P02 review-due case becomes visible after 2026-11-19 10:00 UTC. Holdout
cases are reserved for final evaluation.

### P08b live result

Against backend merge `bc2b78d` and PostgreSQL 18.7 with migration 004
and `pg_trgm`, the browser found 3 of 3 development conflicts and flagged
0 of 3 development decoys. It opened both exact citations for all four
visible conflict candidates (eight citations total) and checked the two
freshness rules. Support could read its visible findings and received a
permission-safe 403 when attempting to review. An accepted review survived
reload. A second session recorded a rejection, the stale form received 409,
and a refresh showed the rejected state.

G3 passed on `a94152d`. Chromium verified all eight conflict and decoy
cases across the development and refreshed holdout splits. It detected
4 of 4 actual conflicts, flagged 0 of 4 decoys, and opened both exact
passages for all four alerts. See the [gate results](../../docs/ROADMAP.md#evaluation-gates).

## P09b source lifecycle

Apply migrations through 005 to fresh disposable PostgreSQL with `pg_trgm`.
Run the API and worker and seed P02 with the command under Live G1. Set the
two synthetic E2E credentials and use the same `DATABASE_URL` as the
disposable API. Build and start the web application in live mode.

```sh
uv run --isolated --no-project --with playwright==1.65.2 --with 'psycopg[binary]>=3.2,<4' \
  python tests/e2e/p09b_lifecycle.py --base http://127.0.0.1:3000
```

The browser imports two versions of one synthetic source, switches between
Engineering and Support, and checks search counts, answer citations,
impact, and findings. It also compares missing and inaccessible errors
through the web proxy, checks keyboard confirmation and a delayed search
across a session switch, and retries a failed cleanup status lookup. The
runner holds the worker's blob lock briefly to check that old evidence and
derived results are unavailable while cleanup is pending. It then releases
the lock and waits for completion. The journey uses no holdout cases.

### P09b live result

Against P09a merge `dbe878d` and PostgreSQL 18.7 with migration 005 and
`pg_trgm`, the browser verified four result surfaces across both personas,
two source versions and one scoped cleanup job. Cleanup was held pending so
the browser could verify that permissions and deleted evidence were enforced
before and after physical cleanup. The browser also recovered from an
interrupted delete submission and a failed job-status request. The P02
seed comprised 56 source versions and 38 Support grants. The subsequent
G4 full-suite and holdout results are recorded below.

## G4 frozen evaluation

The [G4 evaluation report](../../docs/product/g4-evaluation.md) records the
full 48-case run, the 16-case holdout, direct permission checks, and the
commands for reproducing both the HTTP evaluation and the browser smoke
checks. Run the frozen evaluation before browser journeys that change
source or review state. Use `p10_g4.py --holdout holdout-v2` for the refreshed
holdout and `--holdout holdout` for the original regression.

## P10 G5 rehearsal

The [demo runbook](../../docs/demo/README.md#g5-rehearsal-record) gives
the continuous browser walkthrough and extractive baseline timing
commands. Use a fresh synthetic seed for each walkthrough because it
records a finding review. The
[G5 verification record](../../docs/product/g5-verification.md) tracks
model measurements and the remaining two-developer rehearsals.

## Rekha Google sign-in

Build the web app first. This browser check uses a loopback simulation of Neon
and the synthetic mock workspace. It exercises keyboard sign-in, the verifier
exchange, session persistence, source import, sign-out, and denial of direct
workspace requests for signed-out and wrong-domain users.

```sh
python3 .agents/skills/webapp-testing/scripts/with_server.py \
  --server 'python3 tests/e2e/rekha_google_auth_fixture.py' --port 3218 \
  --server 'cd apps/web && AIGNITE_MODE=mock AIGNITE_GOOGLE_LOGIN=1 AIGNITE_GOOGLE_EMAIL_DOMAIN=work.example NEON_AUTH_BASE_URL=http://127.0.0.1:3218/auth NEON_AUTH_COOKIE_SECRET=local-fixture-secret-public-test-value exec node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3217' --port 3217 \
  -- uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_google_login.py
```

Use the [Google sign-in guide](../../docs/product/google-sign-in.md) for the
separate live provider and work-account consent check.

## Rekha email sign-in

Build with `npm --prefix apps/web run build`. Use the loopback fixture to
exercise email signup, sign-in, reload, sign-out, and direct entry into a
personal workspace through the live workspace proxy.

```sh
AIGNITE_WORKSPACE_SIGNING_SECRET=synthetic-workspace-signing-key-for-tests \
AIGNITE_NEON_USER_CREDENTIALS='{"engineer":"synthetic-rekha-source-grant"}' \
python3 .agents/skills/webapp-testing/scripts/with_server.py \
  --server 'python3 tests/e2e/rekha_google_auth_fixture.py' --port 3218 \
  --server 'cd apps/web && AIGNITE_MODE=live AIGNITE_API_BASE_URL=http://127.0.0.1:3218 NEON_AUTH_BASE_URL=http://127.0.0.1:3218/auth NEON_AUTH_COOKIE_SECRET=local-fixture-secret-public-test-value exec node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3217' --port 3217 \
  -- uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_email_login.py
```

## Answer and search status browser check

For the answer and semantic-search status check, start a live API and web
server with a synthetic demo credential and no optional models, then run:

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/rekha_ai_status.py --base http://127.0.0.1:31873 \
  --credential status-synthetic-engineering
```

The check opens the feature explanation and administrator guides, submits a question through the
live workspace proxy. The supplied credential must match the API's synthetic
Engineering credential.

## Workspace Gemini browser smoke

Use a fresh disposable PostgreSQL database and a private API environment
with `AIGNITE_GEMINI_AVAILABLE=true`, a test Fernet encryption secret, and the
same `AIGNITE_WORKSPACE_SIGNING_SECRET` in the API and web environments.
Apply migrations and run the usual ingestion worker.

From `services/api`, run `PYTHONPATH=. uv run --locked python tests/gemini_browser_api.py /tmp/rekha-gemini-outage`.
This starts the API on port 15649 with synthetic Gemini responses. From the
repository root start `python tests/e2e/rekha_google_auth_fixture.py` on port
3218. Run the web verification build on port 3217 with the following settings:

- `AIGNITE_MODE=live` and `AIGNITE_API_BASE_URL=http://127.0.0.1:15649`
- `AIGNITE_GOOGLE_LOGIN=1`, `AIGNITE_GOOGLE_EMAIL_DOMAIN=work.example`, and `NEON_AUTH_BASE_URL=http://127.0.0.1:3218/auth`
- A synthetic `NEON_AUTH_COOKIE_SECRET` of at least 32 bytes and `AIGNITE_NEON_USER_CREDENTIALS={}` so the fixture account gets a personal workspace

From the repository root run:

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/rekha_gemini.py --outage-flag /tmp/rekha-gemini-outage
```

The browser uses the real Rekha API, worker, and database. The synthetic
Gemini adapter simulates an outage while the flag file exists. Use an unused
flag path and pass the same path to both commands.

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

```sh
AIGNITE_MODE=mock python3 .agents/skills/webapp-testing/scripts/with_server.py \
  --server 'cd apps/web && exec node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3105' \
  --port 3105 -- uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/p05_workspace.py mock
```

The browser checks Markdown and JSON imports, size and format validation,
job completion and partial failures, retry after a poll error, empty and
pending search, grounded answers and abstention, exact-version citations,
permission-safe errors, keyboard focus, and the narrow layout. Add
`--screenshot /tmp/p05-citation.png` to capture citation and mobile views.

## Live G1

Use a running P04 API and worker with migrations applied to an empty,
disposable PostgreSQL database. Use the same `DATABASE_URL` as the API.
Set `AIGNITE_E2E_ENGINEERING_CREDENTIAL` and
`AIGNITE_E2E_SUPPORT_CREDENTIAL` to the credentials provisioned by that
API. From the repository root, seed P02 through the real intake route
and assign Support grants from the manifest.

```sh
uv run --isolated --no-project --with 'httpx>=0.28,<1' --with 'psycopg[binary]>=3.2,<4' \
  python tests/e2e/p05_seed.py --api-base http://127.0.0.1:8000
```

Start the web application in live mode with `AIGNITE_API_BASE_URL` pointed
at that API. Run the browser journey against the web origin.

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/p05_workspace.py live --base http://127.0.0.1:3000
```

The runner imports Markdown and JSON, polls both jobs, searches for the
Ordering passage, runs the ten development-only G1 smoke questions, opens
each displayed search and answer citation, and checks abstention and cited
source versions against the gold hashes. It compares the errors Support
receives for a known restricted citation and an unknown citation. Grade
claim wording and complete the broader permission suite separately.
For the scaffold only, use `scaffold` with the same live-mode web setup to
verify its safe missing-search state.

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

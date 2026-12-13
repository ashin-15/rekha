# Rekha workbench

For the Neon-backed local stack, including migrations, credentials, and the
API and worker startup commands, see the [Neon setup guide](../../docs/product/neon-setup.md).

Run from the repository root.

```sh
npm --prefix apps/web ci
AIGNITE_MODE=mock npm --prefix apps/web run dev
```

Open <http://localhost:3000>. Mock mode uses the shared synthetic OpenAPI
`0.1.0` examples and displays a persistent mock label. Try searching for
`ordering checkout` or asking `What must Ordering obtain before confirming
a production checkout?` Importing a file simulates job progress and does
not update the canned search or answer evidence. A file named
`indexing-failure.md` exercises the mock job failure.

Live is the default. Set `AIGNITE_API_BASE_URL` to the API's base URL and
configure [Neon Auth](../../docs/product/email-sign-in.md). Open `/login` to
sign in or create an account with an email address and password. Signing in opens
your workspace directly.
Use HTTPS outside localhost.

See the [production runbook](../../infra/rekha-production.md) for the EC2
configuration and release checks.

## Account access

The Next.js proxy checks the Neon session and signs a short-lived credential
for the account's private workspace. Accounts with an explicit existing source
grant keep their assigned access. The API enforces workspace and source
visibility. **Sign out** ends the Neon session. Deployments that already use
Google can keep it as a second sign-in option.
[Google sign-in setup](../../docs/product/google-sign-in.md)

On desktop, the sidebar contains the Rekha brand and collapse control from
the top of the workspace. The utility bar contains Global search, connection
status, account controls, and the theme switch. Below 1024px, desk navigation
remains a horizontal row below the branded utility bar.
Overview, Ask Rekha, Knowledge Health, and Knowledge Hub use centered content
up to 1280px wide. Knowledge Graph and Impact Studio use the available width.
Each desk pairs its title with a short description and keeps page actions
beside the heading when space allows.

The workbench starts in dark mode. Use the **Dark mode** switch in the utility bar
to change the theme. Rekha saves that choice in the current browser.

The workspace opens on **Overview**. Each desk has its own address for direct
links and browser history. Overview shows visible open findings and recent
indexing failures in separate cards. Quick actions below the summary open the
five other desks. Ownership gaps flag documented production systems without an
active accepted owner. Each gap links to a source that identifies the system.
Select a count to open the matching review queue. Use **Global search** to
open source search from any desk. In **Knowledge Graph**, choose one of up to
four starter entities from your workspace or find a system by name or alias.
Selecting an entity opens its relationship map automatically. The canvas fills
the available workspace, with search floating at the top-left. Open **Filters
and relationship evidence** to filter by relationship or environment, explore
neighbors through the accessible list, and open an edge's exact source passage.
The view supports up to eight expanded neighborhoods. Expansion refreshes prior
neighborhoods so revoked evidence is removed; **Retry graph data** retries a
failed request.

In **Impact Studio**, configure a change beside the results when space allows;
on narrower screens the panels stack. The configuration stays available after
analysis so you can revise the inputs and analyze again. Related work appears
below the workspace.

Choose **Ask Rekha** to search or ask a question. If Rekha abstains, choose
**Search source passages** to move the submitted question into the Search
field. Edit it there or submit it as-is. Results show each passage's source
origin. Open a citation to read the exact passage, version, and locator in
the evidence inspector. On wide screens, continue working beside the inspector.
On smaller screens, the passage opens in a focused sheet. Press Escape to
return to the citation.

In live mode, open **Saved conversations** from **Ask a question** to start
or reopen a private thread. Saved answers are available across reloads as
long as their exact source versions remain accessible.

In **Search**, choose a **Source origin** and select **Search sources** to
apply it. Choose **All origins** and submit again to clear it. The selector
offers Markdown upload, Plain text upload, Ticket export, and Message export.
**Search source passages** opens an unfiltered Search draft for the submitted
question. In mock mode, try `ordering checkout` with Markdown upload, then
with Ticket export for an empty result. Live filtering requires the R3 API.
Search passages highlight each submitted word by default, including matches
inside longer words. After a search finishes, **Highlight matches** appears
beside the Search results heading, wrapping below it on phones. Choose
**Exact phrase** to highlight only the full submitted phrase; the choice
updates existing results without a new search.

To switch accounts, sign out and sign in with the other account. For a
synthetic run using the demo credential mode, use **Disconnect** to switch
personas. In **Knowledge Hub**, the Documents card shows visible documents, their origin,
active version, and latest indexing status. Longer version IDs show eight characters followed by dots;
use the adjacent copy icon for the full ID. Hover or focus the relative indexing
time to see its exact local timestamp. Use the refresh icon beside **Import
Source** to reload the inventory. Use **Replace** for Markdown and
plain-text uploads, or the trash icon to remove an authorized document and its
versions. Deletion opens a confirmation modal; Cancel or Escape keeps the
document. Failures stay in the modal for retry, and accepted deletion shows
cleanup progress. Connector-managed files follow the provider workflow. Workspace admins can
configure, test, and sync WebDAV from its separate **WebDAV integration** card when
the API and worker are configured for administration. Mock mode
shows a sample inventory. **Indexing status** has its own card below Documents;
it remains available while an import continues across desk navigation.

In a live workspace, choose **Clear imported documents** in the Documents card
and review the count before confirming. It removes all versions of the imported
documents your session can delete, including documents on later pages. The
removal applies to everyone with access to those documents. WebDAV documents
are managed through the WebDAV integration. The button is unavailable during
an active import in the current tab. If clearing stops partway through, review
the refreshed inventory and choose the action again to confirm the remaining
documents. Cleanup for accepted removals runs in the background.
To verify this flow against an empty, disposable live workspace, run
`uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/rekha_clear_imports.py --base http://127.0.0.1:3000`
from the repository root with the synthetic Engineering credential set.

In **Knowledge Hub**, choose **+ Import Source** in the page header, then drop
files into the modal or select them with the file picker. Review the source keys
and choose **Import sources**. The modal closes when an import starts; indexing
progress stays visible in Knowledge Hub. Closing the modal keeps selected files
and active imports in the current tab. **Replace** opens the same modal with
the existing source key and format. Rekha limits
how many files are uploading and awaiting indexing, then starts more as jobs
finish. The batch count includes each file that finished or needs attention.
Markdown and text files in a batch need distinct keys. To replace a source,
import it using the same source key and format.

Rekha retries temporary status failures automatically. If an upload reports
**Upload acceptance unknown**, check the source inventory before trying that
file again. Imports continue when you switch desks. Keep the tab open until
all files are submitted. Refreshing or closing the tab discards files that
are still waiting in the browser. The server continues indexing accepted files.

In live mode, open a citation and choose **Delete this source** to confirm
deleting the whole source and its versions. The API decides whether the
session can delete it. After acceptance the workspace clears the cited
results and shows cleanup status. Use **Retry status** after a polling error
to resume checking the same job. This flow requires P09a and migration 005.

Choose **Impact Studio**, find the changed entity by name or alias, describe the
proposed change, and choose a UTC effective time and hop limit. **Analyze
change** opens the Change Brief with affected systems, their closest hop
distance, documented owners, and the analysis scope. Select a system to
read its closest dependency's supporting passage and open exact dependency
or owner evidence. Select it again to clear the selection. **View dependency
map** opens the graph, and map selection highlights the same systems and
paths. The path list also works on narrow screens and for results that
are too dense to graph. Use **Edit change** to reopen the analysis form.
In mock mode, the prefilled Auth API example shows a direct and an indirect
path. Choose one hop to try the cutoff or change the effective time to
try the no-path example. Live impact analysis requires P06 and P07a.

In the Change Brief, choose **Load open findings** to see currently visible
conflicts, pending dependencies, and freshness findings connected to the
analysis. Open both passages for conflicting guidance. Freshness can come
from a different passage in the same active source version. The brief shows
when more pages remain or when findings may lack a verified link. Use
**Refresh findings** to recheck visibility, or **Analyze change** again after
sources change.

Choose **Knowledge Health** to filter documentation findings by type and review
status. Each selection updates the list immediately; use **Retry findings**
if loading fails. Compare both exact passages, values and effective scopes for a
conflict candidate. Freshness findings show their rule and any explicit
review date. Engineering can accept or reject a finding with a reason.
Refresh findings to see the recorded status. Live findings require P08a
and migration 004. Mock reviews are simulated and persist across reloads
in the current browser session.

The [browser test guide](../../tests/e2e/README.md) contains the mock and
live acceptance commands, including the P09b lifecycle journey.
The P04 cross-source follow-up passed
the live browser run with all ten development cases. See the test guide
for the tested backend revision and earlier baseline results.

The Sources desk also accepts the synthetic Backstage snapshot as `.yaml` or
`.yml`. The catalog and environment in the snapshot header determine its
stable source identity. Upload a complete updated snapshot to replace it.
Use **Backstage catalog** in the Search source-origin selector. Dependency
and owner citations in the Change Brief show the original scalar and YAML
field path. Live import uses API migration 007 and the indexing worker.
Mock intake accepts the shared synthetic example and shows fixed sample
results. [Catalog format and examples](../../packages/contracts/README.md#r4-synthetic-backstage-catalog-snapshot)

In **Impact Studio**, select a changed entity and open **Related work** to see
its cited tickets, decisions, and directed API relationships. Use **More
related work** for the next page and **Refresh related work** after changes
to source access. API relationships identify the canonical peer and open the
declaration that names it. Related work uses the active source and current
session grants. The live API requires migration 008.

In the R9 pilot, run **Impact Studio** and choose **Load open findings**.
The brief shows open findings that match the analyzed entities and scope.
Open either side of a conflict in the citation drawer. If a page is partial,
use **Next findings page** to inspect more results. **Refresh findings**
starts again with the latest visible findings. After a change to the
underlying sources, rerun **Analyze change** to refresh the impact paths.

The live R6 pilot synchronizes Markdown from a read-only WebDAV collection.
Synced passages appear under **Markdown upload** in Search, with exact
version citations. Source and graph visibility follow the current provider
permissions after each successful sync.
[WebDAV browser acceptance](../../tests/e2e/README.md#r6-webdav-connector-browser-acceptance)

Regenerate the contract declarations from the repository root using the
approved OpenAPI `0.1.0` contract.

```sh
npm exec --yes --package openapi-typescript@7.10.1 -- openapi-typescript packages/contracts/openapi.yaml --output apps/web/src/generated/contract.d.ts
npm --prefix apps/web run build
npm --prefix apps/web run typecheck
```

When the development preview is running, use an isolated verification build:

```sh
npm --prefix apps/web run build:verify
AIGNITE_MODE=mock NEON_AUTH_BASE_URL= NEON_AUTH_COOKIE_SECRET= AIGNITE_GOOGLE_LOGIN=0 \
  npm --prefix apps/web run start:verify -- --hostname 127.0.0.1 --port 3106
```

These scripts share `dist/verification` and leave the development server's
`.next` output alone. The normal `build` command and production deployment
still use `.next`; stop the development server before building into that
same directory. `AIGNITE_NEXT_DIST_DIR` optionally selects another dedicated
output directory and must match between build and start.

If an earlier build replaced a running preview's files, stop and restart
the dev server, then reload the browser. Do not work around mismatched
server/client markup by suppressing hydration warnings. The browser guide
includes a [development hydration regression](../../tests/e2e/README.md#development-hydration).

## Workspace AI providers

Ask Rekha displays its configured answer route and local semantic search
readiness. A configured provider can still fail at request time; answers show
the method actually used when known. Semantic readiness does not mean that all
documents have been embedded. Open **About these features** for a plain-language
explanation, then **For administrators** for setup guides. On a hosted deployment, contact its operator to change
these server settings. Mock mode shows simulated results instead. Experimental
Ollama answering is not routed for personal workspace owners; deployment-wide
cloud providers take priority when configured.

A live deployment can enable Groq and paid Gemini automatically for every
signed-in workspace. In a signed-in personal workspace, open **Settings → AI** to add and test
Gemini authorization keys from paid Google Cloud projects. Enable sharing
after at least one key is ready. Ask Rekha displays verified excerpts and
citations. Choose **Summarize with Groq** or **Summarize with Gemini** on an indexed Knowledge Hub
document to view highlights and their source citations.

See the [API setup and rollout guide](../../docs/backend/workspace-gemini.md)
for the deployment switch, secrets, and rotation.

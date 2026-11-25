# R6 WebDAV Markdown pilot

The connector polls one configured WebDAV collection into the Rekha demo
workspace under OpenAPI `0.1.0`. It issues `PROPFIND` for inventory and
`GET` for Markdown and permission checks. A mounted filesystem, a public
share URL, or the inventory credential alone cannot establish Rekha grants.

## Provider and accounts

Provision three distinct Basic-auth accounts for a synthetic pilot.

| Account | Provider permission | Rekha access |
| --- | --- | --- |
| Inventory | Complete `Depth: 1` collection listing, including resources inaccessible to both readers | None |
| Engineering | Read access only to documents Engineering should see | Engineering persona |
| Support | Read access only to documents Support should see | Support persona |

Configure the provider to return a single, complete, nonpaginated
`DAV:multistatus` response for the inventory account, including the
collection itself and every direct member with successful
`DAV:resourcetype` properties. Ensure denied reads return 403 or a masking
404, invalid credentials return 401, and caches vary on authorization or
are disabled. Each reader's GET must return the original bytes for access
to count. The provider must enforce its permissions independently for each
account. The connector trusts this inventory guarantee because WebDAV
does not provide a completion token that can identify a silently omitted
member. Check the guarantee with a known inventory containing a
document restricted to each role before enabling the connector.
[WebDAV PROPFIND and Multi-Status](https://www.rfc-editor.org/rfc/rfc4918.html#section-9.1)

Use HTTPS, or plain HTTP on a literal loopback address for local testing.
The collection URL requires a trailing slash and no credentials, fragment,
or query string. The connector accepts absolute URLs on the configured
origin or path-absolute hrefs inside the collection. It rejects redirects.
It examines up to 100 direct members, skips nested collections and
non-Markdown files, and accepts up to 2 MiB per response with a five-second
socket timeout. Markdown must be nonempty UTF-8 without null bytes.

## Run the connector

Load the shared database and private storage settings used by the API and
worker. Load the following provider settings into the connector environment
from your secret store or a private shell file outside Git.

- `AIGNITE_WEBDAV_URL`
- `AIGNITE_WEBDAV_INVENTORY_USER` and `AIGNITE_WEBDAV_INVENTORY_PASSWORD`
- `AIGNITE_WEBDAV_ENGINEERING_USER` and `AIGNITE_WEBDAV_ENGINEERING_PASSWORD`
- `AIGNITE_WEBDAV_SUPPORT_USER` and `AIGNITE_WEBDAV_SUPPORT_PASSWORD`

From `services/api`, apply migration 009, start the updated API and worker,
then run a single poll or keep one poller running.

```sh
uv run --locked python -m p03.db
uv run --locked python -m p03.webdav
uv run --locked python -m p03.webdav --interval-seconds 30
```

A single poll returns 0 after successful reconciliation and 1 on
uncertainty or failure. The continuous command retries after the configured
interval, measured from the end of the previous poll. A poll logs only
aggregate queued, grant change, removal, and uncertainty counts. The worker
process handles jobs after the poll commits. Keep both processes running.
A stopped connector or unavailable database leaves the last committed
grants in effect until reconciliation resumes.

## Visibility, refresh and deletion

- The canonical collection URL namespaces document identities. The canonical
  absolute resource URL is the source key input. A rename is a deletion and
  a new source. A path recreated after physical cleanup starts a new document
  with new citation IDs. Use one fixed collection in the pilot database.
- Connector documents and manual uploads have distinct identities even
  when a source key or bytes coincide. Raw bytes live in the existing
  private content-addressed store and use the standard reference-aware
  deletion path. Provider URLs appear in citations; use only provider
  locations approved for the mapped readers. The existing search origin
  for connector Markdown is `markdown_upload`; the contract has no
  connector-specific origin.
- A successful 200 GET grants the corresponding persona access when the
  Markdown validates and all successful readers receive identical bytes.
  A 403 or masked 404 removes that reader's grant. Other GET failures,
  divergent bytes, or invalid content withdraw both grants for that
  resource. A failed or incomplete inventory withdraws all grants for its
  collection and retains the documents for the next complete poll.
- New content uses the existing worker and immutable versions. A changed
  resource is hidden until its current bytes are indexed, preventing newly
  granted users from seeing the prior revision. Permission-only changes
  update grants at commit without indexing again. Reverting to previously
  indexed bytes reactivates their immutable version; late jobs cannot
  activate superseded content.
- A successful complete inventory tombstones missing paths immediately
  and queues physical cleanup. The next poll finds deletions that occurred
  during downtime. Manage persistent deletions in the provider because a
  resource that remains upstream can be reimported on a later poll.

Measure content lag from the upstream edit to the first cited replacement
visible after worker processing. Measure permission lag separately from the
provider ACL change to the first API denial of previously visible evidence.
A change that happens during a scan may be observed on the next scan.
Provider changes are subject to polling delay; neither path is transactional
across the provider and Rekha.

Run [backend HTTP and worker tests](../../services/api/tests/README.md#webdav-connector)
against disposable PostgreSQL. Exercise a visible citation and graph edge
before a provider revocation, check both disappear along with search results
after reconciliation, and compare the response to an unknown evidence ID.


## Knowledge Hub administration

Apply the current migrations and set `AIGNITE_WEBDAV_ALLOWED_ORIGINS` and
`AIGNITE_WEBDAV_ENCRYPTION_KEY` on the API and ingestion worker. Provide a
comma-separated list of approved provider origins, including a port when it
differs from the scheme default. Use a dedicated origin for WebDAV. Generate
the Fernet key with `uv run --locked python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'`
and store it in the deployment secret store. Enter provider credentials
in Knowledge Hub. Rekha encrypts them before storage and omits them from
configuration responses and run history.

Personal workspaces use one inventory account and one independent reader.
The demo workspace maps two independent readers to Engineering and Support.
A connection test checks provider responses without indexing or changing
grants. Sync reconciles grants and queues indexing through the ingestion
worker. One queued operation is allowed per workspace. The worker commits
the run result and reconciliation together. A worker restart retries
uncommitted work. Configure and operate a collection through one path per
workspace. Coordinate a switch from the operator poller by stopping it
before the first managed sync.

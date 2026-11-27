# Google Workspace source access

Use this kickoff when company-managed membership and source grants are
approved. Rekha already offers Neon Google sign-in and opens a private
workspace for each account. The web proxy signs short-lived workspace
credentials for OpenAPI `0.1.0`. Explicit legacy grants can retain demo
access. See the [Google sign-in guide](../google-sign-in.md) for the
verified redirect and outstanding company OAuth checks.

```text
First confirm the approved Google Workspace organization and how employees
are enrolled, assigned source grants, and removed. Preserve the existing
Google sign-in and source visibility until the replacement is verified.

Use one lane at a time. The first slice is an ashin-product design and
acceptance task. Write only docs/product/google-workspace-access.md and
tests/e2e/rekha_google_workspace_access.py. Read apps/web/**, services/api/**,
docs/backend/**, packages/contracts/**, and all shared docs. Treat everything
outside the two writable paths as read-only in this slice. Request a separately
approved backend task and shared contract change before editing those paths.
See the repository instructions in AGENTS.md.

Inspect Git status, fetch, compare HEAD with the upstream and integration
base, and preserve committed, staged, unstaged, and untracked work. Commit
or push only with explicit authorization.

Read docs/product/google-sign-in.md, apps/web/src/server/auth.ts,
apps/web/app/api/workspace/[...operation]/route.ts, apps/web/README.md, and
the approved authorization contract. OpenAPI 0.1.0 is the baseline. Agree
on the identity and authorization contract before switching the web client.

Acceptance requires an approved employee to sign in once and see only
their assigned sources. A verified account with no membership or grant
must have no source access. Reject unknown, revoked, or mismatched identities
on direct API requests. Preserve separate Engineering and Support access,
including permission-safe search results, exact citations, and import and
delete policy. Use Neon sessions and stable identity IDs to link grants.
A company email domain alone must grant no source access.

Run npm --prefix apps/web run typecheck and npm --prefix apps/web run build,
the Google sign-in browser regression in tests/e2e/README.md, and the current
live P05 and P09b journeys. Exercise two approved Google test identities and
one denied identity against an isolated Neon Auth branch and synthetic data.
Record the account verification, sign-out, and revocation outcomes.

If Google Drive becomes an approved source connector, give its read scope,
consent, source grants, ingestion, and disconnect behavior a separate task.
```

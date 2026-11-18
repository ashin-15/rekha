# Aignite source workspace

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
enter the issued Aignite session credential in the browser. Use HTTPS when
accessing a non-local workspace. The credential lives in workspace memory
for the session. Disconnect or reload to clear it. The Next.js route forwards
the credential and only the P05 operations. The API determines the effective
persona, grants, and source visibility.

The [browser test guide](../../tests/e2e/README.md) contains the mock,
scaffold, and live G1 commands. The P04 cross-source follow-up passed
the live browser run with all ten development cases. See the test guide
for the tested backend revision and earlier baseline results.

Regenerate the contract declarations from the repository root after an
approved OpenAPI update.

```sh
npm exec --yes --package openapi-typescript@7.10.1 -- openapi-typescript packages/contracts/openapi.yaml --output apps/web/src/generated/contract.d.ts
npm --prefix apps/web run typecheck
npm --prefix apps/web run build
```

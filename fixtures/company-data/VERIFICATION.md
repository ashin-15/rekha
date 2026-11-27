# Company data live verification

Historical result: on 2026-11-27, branch commit `91dd3d1` was checked with OpenAPI `0.1.0`,
PostgreSQL 18.7, a disposable database and source directory, the local API and
worker, and a production webpack build of the live web app. Semantic retrieval
was disabled. The two datasets were uploaded into the same disposable test
workspace for this smoke test; their identifiers and organizations are not
combined or interpreted as a single graph.

All 108 files were imported through Knowledge Hub in batches of ten. Every
job displayed **Import complete**: 107 text files each reported one source
ready and the JSON export reported 28, totaling 135. A second browser run
reimported the files and checked these counts. Manifest upload SHA-256 values
matched all 135 records, and the API intake parser accepted 135 sources from
108 files with zero errors. Searches for `Incident taxonomy ownership mapping`
and `INC001 DEP001 A001` returned the intended EnterpriseRAG and Solstice
records respectively; both exact-version citation dialogs opened with source
text. This is a smoke check, not a retrieval quality evaluation.

The earlier browser runner imported both datasets in the former mixed layout.
The earlier `npm run build -- --webpack` passed; the default Turbopack build
failed because its build process could not bind a local port in that environment.

## Separate sample verification

With the new layout, separate fresh disposable PostgreSQL workspaces and
lexical retrieval, the EnterpriseRAG run checked 43 files and 63 sources; the
Solstice run checked 66 files and 72 sources. Each run confirmed its workspace
was empty before importing, then opened the expected search citation. A third
fresh workspace returned an empty document list after startup.

To repeat either check, follow the [live setup](../../tests/e2e/README.md#live-g1),
set `AIGNITE_ENGINEERING_CREDENTIAL`, and use a **fresh disposable workspace
for each run**. These commands explicitly import the selected sample:

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/company_data_import.py enterprise-rag --base http://127.0.0.1:3152
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/company_data_import.py solstice --base http://127.0.0.1:3152
```

The runs recorded here used port `13153` and separate databases. The runner
uploads batches of ten and verifies each file's manifest count; it uses the
web app's suggested text source keys, as a manual upload does.

## Reviewed references and limits

The uploaded Solstice incident `INC001` names `S001`, `DEP001`, and `A001`.
The selected `S001` names `T001` and `DOC-RUN-S001`; `DEP001` names `R001`,
`S001`, and `PR001`; `PR001` names `TASK001`; the selected task names `P001`
and `TKT001`; `TH001` names the incident, task, account and ticket; and
`PM001` names the incident and `DOC002`. These are references in the prepared
source text, not independently verified causal or application graph edges.
The deployment timestamp is later than the incident opening. `PR001` refers
to employee `E009`, and `P001` to team `T004`; neither is included in the
selected files. Other references and EnterpriseRAG project links have not
been comprehensively reviewed. Source archive and original row hashes are
recorded in the manifest and candidate inventories, but originals were not
reacquired and independently rechecked during this live run.

No supported impact or related-work path was verified for this selection.
Continue source provenance and linked-scenario review before treating it as a
complete enterprise graph or claiming end-to-end impact verification.

# Company data live verification

On 2026-11-27, branch commit `91dd3d1` was checked with OpenAPI `0.1.0`,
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

## Repeat the browser check

Use the disposable live database, API, worker, and demo-credential web setup
in [browser acceptance](../../tests/e2e/README.md#live-g1), with semantic
retrieval disabled. Build the web app and start it in live mode. Set the
synthetic Engineering credential in the runner environment and run:

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/company_data_import.py --base http://127.0.0.1:3152
```

The runner uploads batches of ten and fails if any file does not report the
manifest's source count, or either citation cannot be opened. It prints each
file's status; save its output for the run record. The verification used the
same command with `--base http://127.0.0.1:13152`. `npm run build -- --webpack`
passed; the default Turbopack build failed because its build process could not
bind a local port in this environment.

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

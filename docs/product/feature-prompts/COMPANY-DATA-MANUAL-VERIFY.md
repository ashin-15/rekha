# COMPANY-DATA-MANUAL-VERIFY — separate sample verification

Status: completed. The two separate fresh-workspace browser runs passed;
see `fixtures/company-data/VERIFICATION.md`. Source provenance and broader
relationship review remain open; no subsequent feature is agreed yet.

Lane: `ashin-product`; inspect Git status, preserve existing changes, and run
the required upstream check. Commit or push only when explicitly instructed.
Writable: `fixtures/**`, `tests/e2e/**`, `apps/web/**`, `docs/product/**`,
`docs/demo/**`; shared `CHANGELOG.md` is approved for this task. All other
paths are read-only. Contract: OpenAPI `0.1.0`.

Prerequisites: the separate dataset layout and manual upload guide are
committed. Read `fixtures/company-data/README.md`, `manifest.json`, and
`VERIFICATION.md`; inspect `tests/e2e/company_data_import.py`. The 135
manifest records pass hash and API intake checks. Historical browser checks
used a mixed workspace, not the new layout. Preserve `company_manual_test`.

Update the browser runner to require one dataset and run it separately on
fresh disposable workspaces. Check every file count, a search and citation,
and that startup alone imports no data. Leave an empty workspace for manual
testing. Document exact commands and observations, limits, and cross-scope
requests. Review provenance and relationship limits without claiming a
verified causal graph. Run the runner for each dataset, lint, manifest/hash
and API intake checks, and `git diff --check`. Report outcomes and any
blockers. Record the next agreed feature prompt or state none is agreed.

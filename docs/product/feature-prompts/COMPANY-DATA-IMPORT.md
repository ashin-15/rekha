# COMPANY-DATA-IMPORT — live import verification

Lane: `ashin-product`. Inspect `git status --short --branch`, preserve existing
changes, and perform the repository upstream check before editing. Commit or
push only when explicitly instructed.

Writable paths: `fixtures/**`, `apps/web/**`, `tests/e2e/**`, `docs/product/**`,
and `docs/demo/**`. Other paths, including `services/api/**`,
`packages/contracts/**`, and shared root documentation, are read-only unless
separately approved. Follow the shared changelog procedure in the root
instructions. Contract: OpenAPI 0.1.0; use a disposable workspace and synthetic
credentials.

Prerequisites: the company-data preparation task has been committed and
pushed. Read `fixtures/company-data/README.md`, `INVENTORY.md` and
`manifest.json`; review `apps/web/README.md` and `tests/e2e/README.md` for
current live setup. The prepared set contains 135 candidate sources from nine
EnterpriseRAG source types and 32 Solstice tables. The API intake parser
accepted its files locally; source relationships remain incompletely reviewed.
`INC001` has a timestamp inconsistency described in the
inventory. Do not assert a causal dependency from that link.

The original mixed layout's live import, source counts, two searches and
citations were checked; see `fixtures/company-data/VERIFICATION.md` for the
historical result and limitations. Separate upload folders are now prepared.
The separate-layout browser task [COMPANY-DATA-MANUAL-VERIFY](COMPANY-DATA-MANUAL-VERIFY.md)
also passed with a fresh workspace per dataset.
Remaining work: verify source provenance and linked scenarios, finish selection
review, and test a supported impact or related-work path only when source
evidence supports it. Report unresolved
links, failed rows, limitations and any cross-scope requests; do not present
unverified relationships as graph ground truth. Update the applicable product
and fixture guides and status records in the lane. Provide or refresh the next
agreed feature prompt before handoff.

Acceptance: all selected files have accounted-for import outcomes; expected
source counts are reconciled; representative queries and citations are checked
in live mode; claimed relationships have reviewed evidence; and documentation
includes exact commands, observations and limitations. Run the relevant live
browser checks described in `tests/e2e/README.md`, plus manifest/hash and API
intake validation, and report exact commands and results.

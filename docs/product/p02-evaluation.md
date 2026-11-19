# P02 corpus and evaluation

OpenAPI `0.1.0` is the approved contract. Every P02 record and label is
synthetic. The evaluation files describe expected behavior.

## Corpus and seeding

The [manifest](../../fixtures/p02/manifest.json) describes 56 source versions
across Engineering, Finance, and Support. It reuses the five P02a passages
and adds 45 Markdown uploads and six records from one version-1 JSON export.
The 56 versions cover 55 documents. The Receipt delivery guide has an active
seven-day version and a superseded fourteen-day version. Its older version
also supplies a retired Ordering dependency.

- Use the manifest's source keys for uploads. Import
  [team-export.json](../../fixtures/p02/sources/team-export.json) once.
  Each ticket or message refers to its row using `export_index`.
- For a lifecycle seed, ingest receipt version 1 first with the same
  `source_key` as version 2, then activate version 2. The steady-state corpus
  expects only version 2 to participate in answers and traversal.
- Engineering sees every active document. Support only sees versions whose
  `visible_to` includes `persona_support`. Seed those grants through the
  backend's fixture administration. Keep manifest labels, hashes, and
  ungranted source metadata out of Support results.
- Manifest IDs are stable fixture labels and match the P01 examples wherever
  the same source appears. When a live backend creates opaque IDs, record
  the mapping from fixture labels to returned IDs in the test harness.
  Resolve the specific source version and exact quote by line and character
  offsets. Verify byte hashes for upload and export records.
- Use November 20, 2026 at 12:00 UTC as the fixture clock. Where a case has
  `context.as_of`, apply it through the evaluation harness. Pass request fields
  through the API and keep grader context outside the HTTP request.

## Evaluation split

| Category | Development | Holdout | Total |
| --- | ---: | ---: | ---: |
| Direct | 8 | 4 | 12 |
| Cross-source | 5 | 3 | 8 |
| Impact | 5 | 3 | 8 |
| Documentation health | 6 | 2 | 8 |
| Insufficient evidence | 4 | 2 | 6 |
| Permission | 4 | 2 | 6 |
| **Total** | **32** | **16** | **48** |

The split is stratified by category. Documentation health includes three
conflicts and three decoys in development, and one conflict and one decoy in
holdout. Keep [holdout labels](../../fixtures/p02/gold/holdout.json) out of
prompt construction, mock response selection, and retrieval tuning. Static
validation may read the gold files. The G4 review refreshed six used cases in
`fixtures/p02/gold/holdout-v2.json`. The original file remains available for
regression. Use `--holdout holdout-v2` for the refreshed 16-case evaluation.

- **Direct and cross-source.** Score the factual claims and their exact-version
  citations. Equivalent wording is acceptable. Each expected claim must
  have supporting evidence, and each displayed citation must resolve. A
  cross-source answer must cover facts backed by distinct source documents.
- **Impact.** Compare the reachable entities and required witness paths.
  Allow shorter path prefixes in the response when every hop is supported
  and in scope. Check cutoff reasons and each returned edge against the
  reference graph. Reverse `depends_on` for traversal. Exclude sandbox
  dependencies from production paths and exclude open, rejected, and
  unsupported edges. Cycle routes must never repeat an entity.
- **Documentation health.** Match each candidate to the context's claim
  pair. A valid conflict exposes both passages. Scope decoys cover different
  environments, non-overlapping intervals, matching values, and superseded
  sources. Query the approved issues endpoint using only its request fields.
- **Insufficient evidence and permissions.** Check the expected status and
  reason. Audit all response bodies for forbidden IDs, quotes, titles, and
  derived metadata, including paths and counts. Masked resource errors must
  match the unknown-resource response apart from the per-request ID.
  Authorized incidental search hits remain valid if they reveal no restricted
  information.

[Deterministic checks](../../fixtures/p02/checks.json) cover the G1 development
smoke subset, P02a paths, the ledger cycle, the ambiguous Ordering alias,
and ingestion, replacement, revocation, and deletion scenarios. Run these
separately from the 48-case evaluation. Record full and holdout numerators
and denominators when evaluating a running system.

## Verification

Run from the repository root.

```sh
uv run --isolated --no-project --with jsonschema==4.23.0 --with pyyaml==6.0.2 python fixtures/p02/validate.py
uv run --isolated --no-project --with openapi-spec-validator==0.7.2 --with jsonschema==4.23.0 --with pyyaml==6.0.2 python packages/contracts/validate_examples.py
uvx ruff check fixtures/p02/validate.py
uvx ruff format --check fixtures/p02/validate.py
git diff --check
python3 scripts/check_ownership.py --owner ashin-product --base main --worktree
```

The corpus validator checks source hashes, exact spans, export and request
schemas, the 32/16 split, scoped conflicts, and reachability from the gold
graph. Ashin approved the P02 labels on November 18, 2026, as project
lead in place of Theertha's review. The
[G4 evaluation](g4-evaluation.md) records the first full runtime results
for the extractive candidate, including separate holdout denominators.

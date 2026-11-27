# R8 ranking evaluation

**Decision: qualified for opt-in lexical search.** The candidate gained
three complete development cases at recall@10, with no case losses on
development or the reserved ranking split. OpenAPI remains `0.1.0`.

The qualified flag was enabled on the production EC2 API in release
`m4-8c438e8a`. The figures below are the frozen synthetic qualification
results. [Production verification](milestone-4-production.md)

## Frozen comparison

The baseline was `0b90aab`. The candidate puts passages that match the focus
after a colon and space ahead of matches from the full query. The full query
still supplies lexical and trigram results. The trial uses API pool 40 and
returns the first ten results. It changes search only. The answer path,
semantic retrieval settings, and permissions were identical in both arms.
Semantic retrieval and generation were disabled, so the measured model call
count was zero and provider token counts did not apply.

A first set of eight new cases and a second set of eight search questions with
additional context both saturated the baseline. A baseline-only calibration
then tested six queries with pasted rollout context. All six were retained,
including the three the baseline already passed. The final
[22-case supplement](../../fixtures/r8/development.json) was frozen before
candidate implementation. Labels point to exact active passages from the P02
manifest. This measures the context-prefixed query format on one synthetic
corpus.

- Supplement SHA-256: `1d455650132756ac56417f91898021dd2de44b6a14f4938807901d91d87b9d82`
- Candidate `services/api/main.py`: `0a87c9164f824aecc522c25ac91b3925e5c0bc8b469daac4af27ef3754aab63c`
- Candidate `services/api/p04/evidence.py`: `1ef1ed9783bb4c20e42b3ae0ab5522dad18ca75e31dc9d20356fe76a7259e897`
- Reserved `holdout-v2` SHA-256: `a5a0060fb540cfdc1dc3746750a967c6bdf6b95d9b2e5cc2285e75622d2ea342`

Both API processes used loopback and separate equivalent copies of the
unmodified disposable PostgreSQL 18.7 seed. Each measured request was repeated
12 times for warmed latency. The candidate and grading settings were frozen
before the paired reserved run. Only aggregate holdout results are reported.

| Measurement | Development baseline | Development candidate | Reserved baseline | Reserved candidate |
| --- | ---: | ---: | ---: | ---: |
| Complete cases at recall@10 | 32/35 | 35/35 | 7/7 | 7/7 |
| Total search requests graded | 41 | 41 | 10 | 10 |
| Broken exact citation round trips | 0/388 | 0/388 | 0/100 | 0/100 |
| Cases with out-of-scope hits | 0 | 0 | 0 | 0 |
| Masked evidence probes | 35/35 | 35/35 | 35/35 | 35/35 |
| First measured request | 23.2 ms | 41.3 ms | 27.4 ms | 22.6 ms |
| Warmed p50 / p95 | 21.0 / 26.1 ms | 21.1 / 26.6 ms | 20.2 / 24.2 ms | 20.5 / 24.3 ms |

The candidate gained R8-D18, R8-D19 and R8-D20. Warmed p95 rose 1.8% on
development and 0.4% on the reserved split, within the 10% target. Chromium
verified search and citation opening for Engineering and Support in both
arms. A live HTTP check in both arms revoked and restored a Support grant,
deleted the source through the API, and verified the passage disappeared
from search with masked citation responses. The focused backend suite passed
31 tests and skipped 12 vector or model cases in the lexical environment.
The reserved results cover the ranking subset of the refreshed P02 split.
The test does not measure production load or qualify hybrid or model ranking.

Run each arm against its own seed with both E2E credentials and
`DATABASE_URL` set. Use separate output files and supply the actual revision
and API URL for each arm.

```sh
python tests/e2e/r8_ranking.py --api-base http://127.0.0.1:3187 \
  --revision 0b90aab --configuration lexical --repetitions 12 \
  --output /tmp/r8-baseline.json
python tests/e2e/r8_ranking.py --api-base http://127.0.0.1:3190 \
  --revision 0b90aab+focus-trial --configuration focused-lexical --repetitions 12 \
  --baseline-report /tmp/r8-baseline.json --output /tmp/r8-candidate.json
```

Enable `AIGNITE_EXPERIMENT_SEARCH_FOCUS=1` only on the candidate search API.
For the final reserved comparison, add `--holdout holdout-v2` to both runs and
use distinct report paths. The runner creates reports with mode 0600. Keep
reserved reports out of Git and tuning.

## Qualification targets

The following targets were set before R8 tuning. Answer and model metrics
applied to candidates that changed those paths.

- Primary retrieval target is an improvement of at least one case in exact
  supporting passage recall@10 on the matched development set, with no loss
  of case-level recall for queries that already found their expected passage.
  Record per-case expected and returned evidence IDs and reciprocal rank.
- Answer grade, when ranking feeds answers, must meet or exceed the matched
  baseline for correct answer or abstention and cited supporting claim count.
  Require all displayed citations to resolve to the expected active version
  and recorded span. Record regressions by case and claim before deciding.
- Require zero permission breaches, including known-ID probes, revoked and
  deleted evidence, and hidden-source graph expansions. Run the same
  Engineering and Support regression cases for both modes.
- Measure warmed API p50 and p95 across matched repeated requests and report
  cold runs separately. Require warmed p95 within 10% of baseline unless the
  release owner approves a written latency trade-off before tuning. Record
  actual provider-reported input and output token counts per model call, model
  and version, and invocation counts. Graph-assisted work must keep the
  matched model and context budget fixed. Report token changes directly.
- Repeat the paired grading on the sealed holdout once, with the candidate
  frozen. Block promotion on a security or citation failure or a case-level
  regression on the sealed split. Keep trial status explicit if a target fails.

## Scope and grading

The live retrieval evaluator is
[tests/e2e/r8_ranking.py](../../tests/e2e/r8_ranking.py) and this report.
The evaluator submits the original question as a search query
with limit ten and the labeled persona. It counts a passage only when the
returned span contains the exact labeled character range and quote in the
active, permitted source version. Each hit is reopened through the API and
checked against the seeded evidence index. It also compares known restricted
or inactive citation responses with the masked response for a random ID.

A positive case passes when all its labeled passages are recalled. The
evaluator records rank for every gold passage and reciprocal rank for the
first relevant result. Negative queries are included for trust checks and
timing. A paired report checks the fixture hashes, cases, personas and
sample counts, then records case gains, losses and the warmed p95 ratio.

## Measured baseline

API revision `6c18513`, OpenAPI `0.1.0`, disposable PostgreSQL 18.7
with `pg_trgm`, live FastAPI and a separate indexing worker on loopback.
The P05 seeder loaded 56 source versions and 38 Support grants. Semantic
search and model calls were disabled. Both runs used the same unchanged
seed. The second run repeated the baseline to exercise the comparison path.

| Measurement | Baseline | Same-configuration repeat |
| --- | ---: | ---: |
| Development search queries | 19 | 19 |
| Positive cases with every passage in the first 10 | 13/13 | 13/13 |
| Broken exact citation round trips | 0/168 | 0/168 |
| Search cases with a visible out-of-scope hit | 0/19 | 0/19 |
| Masked citation probes | 35/35 | 35/35 |
| First measured search request | 34.9 ms | 31.8 ms |
| Warmed search p50 / p95 | 28.7 / 32.5 ms | 28.0 / 31.5 ms |

Each warmed timing uses five repeated HTTP calls per query (95 samples).
The first request followed seeding, with the API already running. The
repeat used the same still-running API. These are loopback measurements.
No ranking candidate, semantic ranker, answer grading, browser journey,
provider calls or reserved holdout was exercised in this slice.

Fixture SHA-256 values:

- `manifest.json` - `43801a9d03e38ca613db5d4185c5cbbf51f5fdb986524a45d41f1c57d3ff844f`
- `gold/development.json` - `7924b025baec62b97aedad4ed65353c6c844d64fe6175b54b8b799265488dce2`

The historical baseline used the original P02 development split only.
Use the runner from `0b90aab` if reproducing that earlier result.

[Focused search configuration](../backend/README.md#opt-in-focused-lexical-search) ·
[R9 release decision](development-roadmap.md#r9-release-decision)

# R8 ranking evaluation

**Status: development baseline measured. Ranking promotion decision: no-go
on the current development set.** The lexical baseline recovered every
labeled passage within the first four results. The preregistered target of
one additional complete case at rank ten therefore cannot distinguish a
candidate on this set. Keep P02 development as a regression suite and freeze
additional development queries with ranking headroom before tuning. Keep
the reserved holdout separate.

## Scope and grading

The first R8 product slice is the live retrieval evaluator at
[tests/e2e/r8_ranking.py](../../tests/e2e/r8_ranking.py) and this report.
[Existing R8 targets](feature-prompts/R8.md#targets-to-freeze-before-tuning)
still apply. The evaluator submits the original question as a search query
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

## Reproduce and continue

Use the [live seed and setup](../demo/README.md#start-the-live-demo).
Run both arms with freshly seeded, equivalent workspaces for candidate
qualification. Keep retrieval configuration, model settings and corpus
state aligned, except for the candidate change under test. Point
`DATABASE_URL` and both `AIGNITE_E2E_*_CREDENTIAL` variables at the
workspace for the selected arm. Use distinct output paths. From the
repository root, with `httpx` and `psycopg` installed:

```sh
python tests/e2e/r8_ranking.py --api-base http://127.0.0.1:8000 \
  --revision 6c18513 --configuration 'lexical, semantic and model disabled' \
  --output /tmp/r8-lexical-baseline.json
```

For the candidate, supply its actual API revision and configuration and
add `--baseline-report /tmp/r8-lexical-baseline.json`. A comparison on
P02 measures regressions. For promotion, agree and freeze additional
development cases, with exact spans and persona labels, before choosing
and tuning a ranker. Then run the matched answer, browser and lifecycle
checks in the kickoff, and run the sealed holdout after the freeze.
[R8 backend scope](../backend/feature-prompts/R8.md) ·
[R9 handoff](feature-prompts/R9.md)

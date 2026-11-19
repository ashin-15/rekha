# G4 evaluation and backend follow-up

**G4 passed on integrated candidate `cb4a51b`.** The refreshed evaluation
scored **44/48**, including **32/32 development** and **12/16 holdout**.
The original suite scored **48/48 as a regression** after six of its
holdout cases informed the backend fix.

## Integrated verification

Theertha merged backend commit `a699f3d` into local `main` at `cb4a51b`
and reported 38/38 API tests passing. Product independently reran both
48-case HTTP suites from that exact revision against fresh disposable
PostgreSQL 18.7 with the live API and worker. The masked-evidence, strict
abstention, claim support and citation counts matched the table below.
The refreshed run found zero permission leaks, zero broken citations in
114 references, 22/22 supported emitted claims, 6/6 correct abstention
reasons and 35/35 masked evidence probes. Both runs used 56 seeded source
versions and 38 Support grants.

With the integrated API on localhost port 8029 and disposable environment
settings, run from the repository root:

```sh
services/api/.venv/bin/python tests/e2e/p05_seed.py --api-base http://127.0.0.1:8029
services/api/.venv/bin/python tests/e2e/p10_g4.py --api-base http://127.0.0.1:8029 --holdout holdout --output /tmp/g4-original-regression.json
services/api/.venv/bin/python tests/e2e/p10_g4.py --api-base http://127.0.0.1:8029 --holdout holdout-v2 --output /tmp/g4-refreshed-holdout.json
```

## Backend review snapshot

Theertha’s first patch reported 42/48 overall, with 32/32 development and
10/16 holdout cases passing before the follow-up. The follow-up used
P02-D09, D10, D12, X06, X07 and X08 to address the remaining answer misses.
Those six stay in the original regression suite.

The product review ran both suites over live HTTP against an isolated copy
of the uncommitted `theertha/api/g4` patch on `3270fa2`. The patch SHA-256
was `4bc620a7a890c9c71402d511b0219d2f9d10c09b395e5fc04cddfdc3bf636f43`.
The candidate was frozen before the replacement questions were submitted.
The refreshed set retains ten previously reserved cases and adds three
direct and three cross-source questions supported by different corpus
evidence spans. The evaluator keeps their labels on the grading side.

| Measure | Original regression | Refreshed evaluation | Refreshed holdout |
| --- | ---: | ---: | ---: |
| Cases passed | 48/48 | 44/48 | 12/16 |
| Strict abstentions | 6/6 | 6/6 | 2/2 |
| Emitted claims with exact citation support | 30/30 | 22/22 | 3/3 |
| Expected answer evidence spans covered | 30/30 | 22/29 | 3/10 |
| Broken citation references | 0/121 | 0/114 | 0/23 |
| Permission cases with observed leaks | 0/6 | 0/6 | 0/2 |
| Masked direct evidence probes | 35/35 | 35/35 | Full-suite check |

Both runs passed all 32 development cases. The refreshed holdout passed
three of four direct and zero of three cross-source cases. All other
holdout categories passed. Ranked search found 9/9 relevant source
versions for the six replacements. The answer endpoint abstained on
four of those six questions. Keep the individual refreshed cases and
grader output out of backend development.

The independent API run passed **38/38** using `python -m pytest -q` from
the isolated candidate’s `services/api` directory, with
`AIGNITE_TEST_DATABASE_URL` set to disposable PostgreSQL. Chromium ran
the six repaired original cases through the live web proxy and opened
all ten exact claim citations.

With the same seed and credentials, run these before browser flows that
mutate the database:

```sh
services/api/.venv/bin/python tests/e2e/p10_g4.py --api-base http://127.0.0.1:8026 --holdout holdout --output /tmp/g4-original-regression.json
services/api/.venv/bin/python tests/e2e/p10_g4.py --api-base http://127.0.0.1:8026 --holdout holdout-v2 --output /tmp/g4-refreshed-holdout.json
uv run --offline --isolated --no-project --with jsonschema==4.23.0 --with pyyaml==6.0.2 python fixtures/p02/validate.py --holdout holdout-v2
```

## Initial baseline on `3270fa2`

The initial November 19, 2026 run found zero permission leaks
and zero broken citation references in the measured set. All 12 emitted
answer claims had exact support. All six insufficient-evidence cases
abstained, and four gave the gold reason. The P02 acceptance guide requires
both status and reason, so the strict result is **4/6** against a threshold
of **5/6**. The status-only result is **6/6**.

## Frozen P02 results

| Category | Development | Holdout | Full suite |
| --- | ---: | ---: | ---: |
| Direct answers | 6/8 | 1/4 | 7/12 |
| Cross-source answers | 2/5 | 0/3 | 2/8 |
| Impact | 5/5 | 3/3 | 8/8 |
| Documentation health | 6/6 | 2/2 | 8/8 |
| Abstention with expected reason | 2/4 | 2/2 | 4/6 |
| Permission | 4/4 | 2/2 | 6/6 |
| **Total** | **25/32** | **10/16** | **35/48** |

| Metric | Development | Holdout | Full suite |
| --- | ---: | ---: | ---: |
| Observed permission leaks in the six permission cases | 0/4 | 0/2 | 0/6 |
| Broken citation reference occurrences across all cases | 0/83 | 0/21 | 0/104 |
| Emitted answer claims with exact citation support | 11/11 | 1/1 | 12/12 |
| Expected answer evidence spans covered | 11/19 | 1/11 | 12/30 |
| Relevant source versions found in the top five search hits | 19/19 | 10/10 | 29/29 |
| Returned impact edges matching gold scope, direction and evidence | 10/10 | 2/2 | 12/12 |

Each citation occurrence is unique within its response. References that recur
in separate cases count again. The evaluator resolved them using the case
persona and checked the source version, SHA-256, quote, and line and character
ranges. It used the fixture manifest and a read-only database lookup to map
live IDs and canonical offsets. Only contract request fields and live IDs
went to the API. Permission checks covered forbidden IDs, source metadata,
distinct fixture passages, the scoped impact result, and visible conflict
pairs. Direct API checks separately matched **35/35** inaccessible or
superseded evidence responses to the unknown-resource response, allowing
for the request ID. These probes comprised three Engineering and 32 Support
lookups. The six permission cases include direct graph and evidence checks.

All eleven missed direct and cross-source answers abstained despite finding
their relevant source versions in the first five search hits. The same
question text went to ranked search and the extractive answer endpoint. The
candidate exposes no matched graph-assisted versus retrieval-only answering
mode, so the search recall comparison measures source availability only.
The supplied impact clock applies to the eight impact requests. The findings
request has no clock parameter. Conflict grading matched the scoped evidence
pairs and their values.

## Reproduction

Use OpenAPI `0.1.0`, PostgreSQL 18.7 with `pg_trgm` and migrations through
005, the live API and worker, and the P02 seed. The run used two fresh
disposable databases with 56 source versions and 38 Support grants each.
Both runs produced identical case outcomes. The final run scanned for
distinct forbidden fixture passages as well as restricted metadata.
The case results JSON is grader output and includes holdout case IDs. Keep
it out of prompts, retrieval and tuning.

```sh
# From services/api with DATABASE_URL already set for the disposable database.
.venv/bin/python -m p03.db
.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8025
# In a second terminal from services/api with the same settings.
.venv/bin/python -m p03.worker
```

```sh
# From the repository root with the same DATABASE_URL and the two synthetic E2E credentials.
services/api/.venv/bin/python tests/e2e/p05_seed.py --api-base http://127.0.0.1:8025
services/api/.venv/bin/python tests/e2e/p10_g4.py --api-base http://127.0.0.1:8025 --output /tmp/aignite-g4-results.json
uv run --offline --isolated --no-project --with jsonschema==4.23.0 --with pyyaml==6.0.2 python fixtures/p02/validate.py
services/api/.venv/bin/ruff check tests/e2e/p10_g4.py
services/api/.venv/bin/ruff format --check tests/e2e/p10_g4.py
git diff --check
python3 scripts/check_ownership.py --owner ashin-product --base main --worktree
```

The frozen suite ran before the browser flows that modify data. The
[existing live Chromium journeys](../../tests/e2e/README.md) all passed on
the first disposable database. P05 matched 10/10 smoke questions and opened
21 citations. P07b matched 3/3 impact cases and opened eight hop citations.
P08b found 3/3 development conflicts, flagged 0/3 decoys, and opened eight
exact conflict citations. P09b verified four surfaces through both personas,
replacement and cleanup. The full API suite passed **32/32** with
`AIGNITE_TEST_DATABASE_URL` pointed at disposable PostgreSQL and
`.venv/bin/python -m pytest -q` from `services/api`.

The final run made 46 timed primary localhost HTTP requests on an Intel
Core Ultra 9 185H. Median was **24.58 ms**, nearest-rank p95 **37.99 ms**,
and maximum **39.47 ms**. The two masked-resource comparisons, seeding,
additional citation resolutions and browser rendering are outside that
timing sample. The local answerer is extractive with no model call or token
meter. G5 timing and rehearsal remain separate.

## Handoff

Use the [P10 kickoff](feature-prompts/P10.md) for G5 rehearsal on the
integrated candidate. Keep the refreshed holdout results separate from the
development cases used to address future answer quality gaps.

The [Unreleased changelog](../../CHANGELOG.md#unreleased) records the
integrated result.

# P10 G5 verification

**G5 passed and closed on November 22, 2026** for the frozen P10 rehearsal
candidate. The revised sign-off accepts the recorded clean automated boots,
timed uninterrupted live browser walkthroughs, and model evaluation.

On November 20, 2026, two isolated automated boots and both
live browser acceptance sequences passed on candidate
`5719a3707bd27483820b55f1438a7b3ff5ca8cd2` using OpenAPI `0.1.0`.
Both runs used one Lenovo 83CV Linux host with an Intel Core Ultra 9 185H,
Node 26.13.1, npm 12.2.3, Next.js 16.4.6, Python 3.12.14,
PostgreSQL 18.7, and Brave Chromium via Playwright 1.65.2.

## Results

| Check | Run 1 | Run 2 |
| --- | --- | --- |
| Clean isolated boot through seed | 19 s | 18 s |
| Loaded fixture state | 56 source versions and 38 Support grants | 56 source versions and 38 Support grants |
| Refreshed G4 evaluation | 44/48 overall, 12/16 holdout, 35/35 direct evidence probes | Same results |
| Continuous automated browser sequence | 31 s | 31 s |
| Backend process health | No API 5xx or worker tracebacks | No API 5xx or worker tracebacks |

Each G4 run resolved 114/114 citations, supported 22/22 emitted claims,
passed 6/6 strict abstentions, and found zero permission leaks in the
measured checks. Each browser sequence passed P05, P07b, P08b and P09b
against the production web build and live API. It verified 10/10 smoke
questions, 21 search and answer citations, 3/3 impact cases with eight hop
citations, 3/3 development conflicts with 0/3 decoys flagged, and the scoped
source replacement and deletion journey. Mutating checks ran after G4.

The second boot measured **36 sequential answer requests** across two
passes through 18 development questions, yielding 26 answers and 10
abstentions. Median latency was **36.70 ms**, nearest-rank p95 **44.75 ms**,
and maximum **45.56 ms**. The timer measured the loopback
`POST /v1/questions` request through response body receipt using one HTTP
client. It excluded browser rendering, citation follow-up, and seeding.
The answerer is deterministic and extractive. It makes no model calls and
reports no token usage. These measurements are the baseline for comparison
with the required model-backed candidate.

The demo walkthrough also passed twice in fresh synthetic workspaces,
taking **6.99 s** and **7.15 s** in browser automation. Both attempts
completed intake, opened an answer citation, inspected dependency and owner
evidence, recorded and reloaded a conflict review, and verified Support
scope and review denial. An earlier automation attempt used incomplete
impact-heading text. Both corrected runs verified the rendered production
headings. The PostgreSQL-backed API suite passed **38/38**.

## Reproduce the automated checks

For each run, extract the candidate with `git archive <candidate> | tar -x`
into a fresh directory. Start a separate empty PostgreSQL cluster bound
to loopback, use separate private storage and synthetic credentials, and
provision both E2E credential variables. Follow the
[live setup](../demo/README.md#start-the-live-demo) and
[backend setup](../backend/README.md). The automated runs used warm package
caches and fresh dependency installs, builds, databases and storage.
Startup timing began before dependency installation and ended after seeding.

```sh
npm --prefix apps/web ci --offline --no-audit --no-fund
npm --prefix apps/web run build
uv sync --directory services/api --locked --offline
(cd services/api && .venv/bin/python -m p03.db)
```

Start `uvicorn main:app`, `python -m p03.worker`, and `next start` as
documented. Set `API_BASE` and `WEB_BASE` to the running loopback origins.
Run the following from the candidate root. The timing runner comes from
the P10 verification changes and reads the same development fixture as the
candidate. Keep per-case G4 results private to preserve the holdout.

```sh
services/api/.venv/bin/python tests/e2e/p05_seed.py --api-base "$API_BASE"
services/api/.venv/bin/python tests/e2e/p10_g4.py --api-base "$API_BASE" \
  --holdout holdout-v2 --output /tmp/aignite-g5-g4.json
services/api/.venv/bin/python "$P10_TIMING_RUNNER" --api-base "$API_BASE" \
  --candidate 5719a3707bd27483820b55f1438a7b3ff5ca8cd2 \
  --hardware 'Lenovo 83CV, Intel Core Ultra 9 185H'
uv run --offline --isolated --no-project --with playwright==1.65.2 \
  --with 'psycopg[binary]>=3.2,<4' python tests/e2e/p05_workspace.py live --base "$WEB_BASE"
uv run --offline --isolated --no-project --with playwright==1.65.2 \
  --with 'psycopg[binary]>=3.2,<4' python tests/e2e/p07b_impact.py live --base "$WEB_BASE"
uv run --offline --isolated --no-project --with playwright==1.65.2 \
  --with 'psycopg[binary]>=3.2,<4' python tests/e2e/p08b_findings.py live --base "$WEB_BASE"
uv run --offline --isolated --no-project --with playwright==1.65.2 \
  --with 'psycopg[binary]>=3.2,<4' python tests/e2e/p09b_lifecycle.py --base "$WEB_BASE"
```

Set `P10_TIMING_RUNNER` to the absolute path of
[`tests/e2e/p10_g5_timing.py`](../../tests/e2e/p10_g5_timing.py) in the
checkout containing the P10 verification changes.

Run the [automated demo walkthrough](../demo/README.md#g5-rehearsal-record)
against its own fresh seed. Run the backend suite from `services/api` with
`AIGNITE_TEST_DATABASE_URL` set to the disposable PostgreSQL database:

```sh
.venv/bin/python -m pytest -q
```

## Matched model comparison

The separate backend task ran both modes of `POST /v1/questions` under
OpenAPI `0.1.0` on branch `ashin/api/p10-model` from `5719a37`. Both used
Qwen2.5 3B through local Ollama 0.40.16, prompt `p10-spans-v1`, and the
same seeded database, context limits, questions and grader. The model was
unloaded and given the same warmup before each timed arm.

| Measurement | Retrieval only | Graph assisted |
| --- | ---: | ---: |
| Full suite | 40/48 | 39/48 |
| Answer questions | 20/28 | 19/28 |
| Refreshed holdout answer questions | 7/10 | 6/10 |
| G4 strict abstentions | 2/6 | 2/6 |
| Masked evidence probes | 35/35 | 35/35 |
| Broken citations | 0/143 | 0/143 |
| Live calls with provider token counts | 26 | 26 |
| Median reported input tokens | 850 | 735 |
| Median reported output tokens | 9 | 9 |
| Median answer HTTP latency | 10.129 s | 9.539 s |
| p95 answer HTTP latency | 11.416 s | 11.418 s |

Both arms had zero measured permission leaks. Graph assistance changed
the selected excerpts on 12 questions. Retrieval alone passed one question
that graph assistance missed, and graph assistance added zero passing
questions. One graph-arm response failed selection validation, leaving
25 usable provider-counted calls for that arm. Both arms missed the
G4 minimum of 5/6 strict abstentions and remain experimental.

## First independent model qualification

The replacement qualifier applies the existing deterministic answer rules
to the excerpts selected by the model. This rejects quotes that are
authentic but fail to answer the question. The backend development run
improved expected abstentions from 2/5 to 5/5 in both arms. Product ran the
reserved evaluation independently on a frozen retrieval-only copy of
`ashin/api/p10-model-qualification` based on `5719a37`, using the same
local model digest and prompt as the matched comparison and qualifier
`p10-deterministic-v1`.
The Ollama model digest is
`357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`.

| Independent measurement | Retrieval only |
| --- | ---: |
| Full evaluation | 40/48 |
| Development split | 28/32 |
| Refreshed holdout | 12/16 |
| G4 strict abstentions | 6/6 |
| Exactly supported emitted claims | 14/14 |
| Broken citations | 0/106 |
| Observed permission leak cases | 0 |
| Masked evidence probes | 35/35 |
| Live calls with provider token counts | 26 |
| Median reported input / output tokens | 841 / 8 |
| Median / p95 answer HTTP latency | 10.461 s / 11.845 s |

The revised retrieval-only mode passed the G4 thresholds. Among the
26 provider-counted requests, 12 returned answers and 14 abstained after
evidence qualification. Two additional requests abstained before inference.
These timings cover direct loopback answer HTTP requests. The revised
graph arm has development evidence only. The matched model comparison
above records the earlier frozen pair.

The independent run used a fresh production web build, isolated PostgreSQL
cluster, 56 seeded versions and 38 Support grants. It used the
[frozen G4 grader](g4-evaluation.md) with `--holdout holdout-v2` before any
browser mutations. Two separate automated boots each took 22 seconds
through seeding and synthetic model warmup with warm package caches.
The continuous browser walkthroughs passed in 8.10 seconds after grading
and 17.18 seconds on the second boot after synthetic warmup only.
The frozen runtime file manifest SHA-256 is
`8e4d54dd6a61cc6395559a0376078906d858822f4a695c89a18cf1620a91f527`.

**G1 regression on this revision.** The P05 live browser check on the second
boot passed 8/10 questions and opened all ten search citations and seven
answer citations. P02-D03 (document ownership) and P02-X01 (Auth cutover
impact on invoice visibility) returned insufficient-evidence abstentions.
Support received indistinguishable errors for the restricted and unknown
citations. The two missed questions are development cases.

## Frozen rehearsal candidate

The follow-up restored source attribution for document-owner labels and
kept complete causal proofs together for a model decision. It also made
model-mode retrieval ties stable across seeds and removed duplicate spans.
The backend ran the unchanged Chromium G1 suite against both answer modes
on separate fresh seeds. Each mode passed 10/10 questions, opened 10 search
and 11 answer citations, and masked restricted evidence. Both modes passed
the five expected development abstentions and denied the incomplete Auth
cutover chain under Support. The backend suite passed 68 tests and all
47 OpenAPI examples validated.

Product independently ran retrieval-only on `5719a37` with the four-file
runtime snapshot from `ashin/api/p10-g1-regression` under OpenAPI `0.1.0`.
The source manifest SHA-256 is
`83715954072d95418cb450f6d3c1707d272510da0ab628d8d85a73bbe42cd67c`.
It uses the same Qwen2.5 3B digest, prompt `p10-proof-decision-v3`, and
qualifier `p10-deterministic-v2`. To match the measured runtime in the
integrated checkout, verify these SHA-256 file digests before booting:

```text
ad406dc6909c52dd21dc3dee8ee6864f6e8b6572415c016528e6cb907de59d8d  services/api/main.py
02383103fa2c04cfcd4bd5bd950ab12292739847a172d8cbd86f1e415b7d2b96  services/api/p04/evidence.py
642bc5bc8a6fb02e68a3c3f0521d74008c80f10801d9da5302c1997c965da141  services/api/p04/questions.py
dc7aa651596040fab3fd2af557692f8555d08cc87429c15ce7a3c8cc14f00ce3  services/api/p04/model_questions.py
```

| Independent measurement | Retrieval only |
| --- | ---: |
| Full evaluation | 42/48 |
| Development split | 30/32 |
| Refreshed holdout | 12/16 |
| G4 strict abstentions | 6/6 |
| Exactly supported emitted claims | 18/18 |
| Broken citations | 0/110 |
| Observed permission leak cases | 0 |
| Masked evidence probes | 35/35 |
| Live calls with provider token counts | 26 |
| Median reported input / output tokens | 846 / 8 |
| Median / p95 answer HTTP latency | 10.557 s / 12.628 s |

The frozen candidate passed the G4 thresholds, and P02-D03 and P02-X01
both passed. Of the 26 provider-counted requests, 14 returned an answer
and 12 abstained at the qualifier. Two additional requests abstained
before inference. The `p10_g4.py --holdout holdout-v2` run completed
before the browser modified source state. The counts and timings cover
the loopback answer endpoint with the model loaded.

Two clean automated boots on the same Linux host took 15 seconds each
through seed and synthetic warmup with warm dependency and model caches.
The continuous browser walkthroughs passed in 6.51 seconds after grading
and 16.67 seconds on the second workspace after synthetic warmup only.
The live stacks shut down after both runs.

## Closure decision

| Requirement | Accepted evidence |
| --- | --- |
| Two clean boots and two uninterrupted timed walkthroughs | The frozen model-backed candidate passed both automated boots and both live walkthroughs on one host. |
| Smoke and trust checks | Both model modes passed G1 at 10/10. The frozen retrieval-only candidate passed independent G4, including 6/6 strict abstentions, 0/110 broken citations, and 35/35 masked evidence probes. |
| Model latency and provider token counts for at least 20 live calls | Qwen2.5 3B on the recorded Lenovo Linux host supplied counts for 26 retrieval-only calls. Median input/output counts were 846/8 and median/p95 HTTP latency was 10.557/12.628 seconds. |
| Matched graph-assisted comparison | The earlier frozen pair completed the matched evaluation. Its failed abstention thresholds remain part of the comparison record. Closure uses the subsequent qualified retrieval-only candidate. |

The four recorded runtime file digests match the P10 integration merge
`f66e492461042062b020f3872aeee56e3397b032`. This closure applies to that
frozen candidate under OpenAPI `0.1.0`. Later retrieval configurations
have their own qualification record.

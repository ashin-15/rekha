# P04 retrieval and cited answers

Apply [the current migrations](migrations/README.md) before starting the API
and worker. Upload sources, then poll the ingestion job until indexing
succeeds. See the [backend setup guide](../../docs/backend/README.md).

- `POST /v1/search` takes `{"query": "...", "limit": 10}` and returns ranked
  chunks. With local semantic setup it combines English full-text, character
  trigram, vector and graph evidence ranks using reciprocal rank fusion.
  Without that setup it retains full-text and trigram ranking. All signals score only
  active chunks granted to the caller in the caller's workspace. The API
  rechecks those grants before building the response.
- `POST /v1/questions` takes `{"question": "..."}`. The local extractive
  answerer selects verbatim excerpts for direct questions, supported
  clauses, and explicit dependency chains, then re-resolves each citation
  and verifies the claim text verbatim before returning it. Recognized
  current-property questions return `conflicting_evidence` when active,
  visible passages provide different indexed values for the same scoped
  property. An explicit alias question returns `scope_required` when the
  caller's visible graph resolves the alias to multiple environments.
  Other unsupported questions return `insufficient_evidence`. Abstentions
  use generic wording and omit source details.
- `GET /v1/evidence/{id}` returns the active version's exact chunk, original
  content hash, and Unicode offsets in LF-normalized text. Missing, revoked,
  and superseded IDs return the same error shape.

When a provisioned local model and pgvector are available, retrieval fuses
English full-text, `pg_trgm`, and exact cosine vector ranks with RRF (k=60).
Each channel contributes up to 40 candidates. Vector scoring materializes
authorized active searchable chunks first and requires a matching model
fingerprint. The default cosine similarity threshold is 0.35; qualify it on
the target corpus before relying on it for retrieval quality. Final evidence
resolution repeats the permission and active-version checks. Disabling semantic
search or losing its model/storage preserves the original lexical ranking.
When the hybrid pipeline is available, a fourth RRF channel adds current,
accepted graph evidence. Seeds are visible query names/aliases and the first
five authorized retrieved passages. Traversal is limited to eight seeds, two
hops per seed, 100 visited node/scope pairs and 200 edges; each hop stays in one
environment and its evidence is reauthorized before traversal. Graph citations
may be exact sentence chunks outside the lexical index. A graph-read failure
retains the other rankings. The graph snapshot still loads the visible demo
graph; large-workspace snapshot latency remains unmeasured.
See [local vector setup](../../docs/backend/vector-search.md). The
[opt-in P10 experiment](../../docs/backend/p10-model-comparison.md) compares
two local structured-output answering modes on synthetic data. The local answerer follows explicit
three-passage dependency chains within one environment and pairs a general
routing rule with a separately cited response instruction for the same
topic. It also recognizes explicit first-run schedules, request handling
rules, provider pairs, rehearsal prerequisites, and schedule questions with
a replay follow-up. Duration and review-time answers require explicit
statements. The answerer can follow a dependency to its documented
maintainer or retention rule, and pair a scoped change with the alternate
environment's continuing flow and a consumer of that flow. These rules
require evidence for each clause and check that subjects and stated
environments agree. Other causal patterns and paraphrases can still lead
to abstention. The retrieval signals scan
authorized chunks and fuse up to 40 ranks per channel, which targets the demo
corpus. Large-workspace latency has not been measured.

For synthetic development data, use the P02 seed command from the
[live browser setup](../../tests/e2e/README.md#live-g1). It imports source
versions through the live API and applies the Support grants from the
manifest in a disposable database. Markdown and text use family `file`.
Export rows use `ticket` or `message`. Engineering gets the document grant
when it first imports a source.

## Development smoke result

The HTTP regression covers the ten P02 development smoke questions and
the seven G4 development cases flagged in the first evaluation. It
verifies the exact excerpt and source hash for every
claim, opens each citation under the asking persona, and checks the expected
abstention reasons. Separate HTTP tests verify that changes to grants and
active versions affect conflict and scope reasons.
Run the test from `services/api` with `AIGNITE_TEST_DATABASE_URL` set.

```sh
uv run --locked python -m pytest -q tests/test_p04_development.py
```

The separate P05 live browser G1 run also passed all ten cases. See the
[browser acceptance results](../../tests/e2e/README.md#p04-cross-source-follow-up).

## G4 backend candidate

The first backend fix on base `3270fa2` passed the G4 thresholds with 32/32
development cases and 10/16 untouched holdout cases. The follow-up repaired
the six answerable misses (P02-D09, P02-D10, P02-D12, P02-X06, P02-X07,
P02-X08). The unchanged 48-case suite now passes in full as a regression
run. Those six cases informed the fix. Ashin replaced them in
`holdout-v2.json` and independently evaluated the backend snapshot.
See the [product G4 report](../../docs/product/g4-evaluation.md) for that
evaluation and the integrated-candidate rerun.

The rerun used disposable PostgreSQL 18.7, migrations through 005, the live
API and worker, and the unchanged P02 seed.

| G4 criterion | Frozen result |
| --- | --- |
| Zero permission leaks in cases and direct probes | 0/6 permission cases leaked. All 35 inaccessible or superseded evidence responses matched the unknown-resource response. |
| Zero broken displayed citations | 0/121 broken reference occurrences. Chromium opened all ten claim citations for the six repaired answers. |
| At least 90% factual claim support | 30/30 emitted claims had exact support. |
| At least five correct abstentions | 6/6 abstained with the expected reason. |

Run the frozen grader from the checkout that contains `tests/e2e/p10_g4.py`,
after the live P02 seed and before browser tests that
mutate sources or findings. Use the backend candidate's disposable API
database URL and both synthetic test credentials.

```sh
services/api/.venv/bin/python tests/e2e/p10_g4.py --holdout holdout --api-base http://127.0.0.1:8025 --output /tmp/aignite-g4-results.json
```

The grader output includes reserved-case results. Keep it outside source
control and development inputs. Follow the [browser acceptance guide](../../tests/e2e/README.md)
for the seed and live workspace setup.

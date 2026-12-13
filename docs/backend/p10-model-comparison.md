# P10 local model comparison

The experiment runs through `POST /v1/questions` on OpenAPI 0.1.0.
Set `AIGNITE_EXPERIMENT_ANSWER_MODE` on a loopback API process to
`retrieval-only` or `graph-assisted`. The API uses the local extractive
answerer when this variable is unset.

## Comparison design

Both arms use the same seeded database, ranked retrieval, persona, question,
model, prompt, inference settings, and grading. Both run the existing
conflict and ambiguous-alias checks before inference. The alias check is a
shared abstention guard. It supplies no excerpts to either arm.

Both start with the first three ranked passages. The graph arm then favors
up to three passages retrieved through current, accepted relationships,
starting at visibly supported entity names in the question. It follows at
most two hops, using an explicit question environment to constrain expansion.
Both fill remaining positions from the ranked list without duplicates. The
intervention can promote a passage already in the ranked list or bring in
a passage the retrieval-only arm does not see. The telemetry field
`graph_passages` counts graph-selected passages admitted to the prompt,
including promoted passages.

The common limits are 10 candidate passages, four excerpts per passage,
28 excerpts overall, 3,500 UTF-8 bytes for the excerpt array, an 8,192-token
Ollama context window, and 96 generated tokens. The actual input sizes can
differ. The model selects up to four excerpt IDs or abstains. Passage bodies
are untrusted input. Only text that the server can reproduce at exact offsets
appears as a claim. After inference, the API re-resolves every passage whose
excerpts went into context under the same principal and discards answer
selections if access or the active version changed. Conflicts and ambiguous
aliases recognized by the shared deterministic guard retain their existing
abstention reasons. Unavailable inference returns the standard 503 response.
Local Ollama requests have a 60-second timeout to accommodate larger contexts
on CPU; inference that exceeds this limit returns an unavailable response.

## Reproduce the run

Use synthetic sources, a private scratch directory, and a disposable
PostgreSQL database with migration 005 and `pg_trgm`. Set the database,
storage and four API and E2E credential variables described in the
[backend setup](README.md) and [live acceptance guide](../../tests/e2e/README.md#live-g1).
Start the normal loopback API and worker, then seed the database once from
the repository root. Both arm servers point to this one database. Avoid
source or grant mutations while the grader runs.

```sh
services/api/.venv/bin/python tests/e2e/p05_seed.py --api-base http://127.0.0.1:8000
```

Start Ollama in a separate terminal using its own scratch model store.
Pull the public weights before sending any inference requests. Keep both
Ollama and the two API instances bound to loopback.

```sh
P10_RUN=$(mktemp -d /tmp/aignite-p10.XXXXXX)
export P10_RUN
export OLLAMA_HOST=127.0.0.1:11436
export OLLAMA_MODELS="$P10_RUN/ollama-models"
export OLLAMA_NO_CLOUD=1 OLLAMA_NOPRUNE=1
mkdir -p "$OLLAMA_MODELS"
ollama serve
```

Carry the printed or assigned `P10_RUN` path into the API and evaluation
terminals. From the repository root, download the model, capture the local
manifest digest, and warm the model with one synthetic prompt. Use Python
from `services/api/.venv` after `uv sync --locked` in that package.

```sh
export OLLAMA_HOST=127.0.0.1:11436
ollama pull qwen2.5:3b
curl -fsS http://127.0.0.1:11436/api/tags > "$P10_RUN/models.json"
curl -fsS http://127.0.0.1:11436/api/version > "$P10_RUN/provider.json"
(
  cd services/api
  .venv/bin/python - <<'PY'
from p04.model_questions import LocalModel

model = LocalModel("retrieval-only", "qwen2.5:3b", 11436)
ids, usage = model.select(
    "Which color is the synthetic label?",
    [{"id": 1, "source": "Warmup", "text": "The synthetic label is amber."}],
)
assert ids == [1], ids
print(usage)
PY
) > "$P10_RUN/cold-warmup.log"
```

Run the following commands in separate terminals from the repository root
with identical database, storage, and API credential settings. The records
include the mode, prompt version and provider usage fields. They omit
questions, prompts, source text and credentials.

```sh
cd services/api
export AIGNITE_EXPERIMENT_OLLAMA_PORT=11436 AIGNITE_EXPERIMENT_OLLAMA_MODEL=qwen2.5:3b
AIGNITE_EXPERIMENT_ANSWER_MODE=retrieval-only .venv/bin/python -c \
  'import logging, uvicorn; logging.basicConfig(level=logging.INFO); uvicorn.run("main:app", host="127.0.0.1", port=8041)' \
  > "$P10_RUN/retrieval-only.log" 2>&1
```

```sh
cd services/api
export AIGNITE_EXPERIMENT_OLLAMA_PORT=11436 AIGNITE_EXPERIMENT_OLLAMA_MODEL=qwen2.5:3b
AIGNITE_EXPERIMENT_ANSWER_MODE=graph-assisted .venv/bin/python -c \
  'import logging, uvicorn; logging.basicConfig(level=logging.INFO); uvicorn.run("main:app", host="127.0.0.1", port=8042)' \
  > "$P10_RUN/graph-assisted.log" 2>&1
```

After freezing the candidate and prompt, run each grader once, sequentially,
from the repository root. Use fresh API logs and keep other clients off these
ports until the grader finishes so each metric row matches a single case by
order. The reserved case results and disagreement IDs belong in private
scratch storage. Use the same grader for both arms. Between arms, run
`OLLAMA_HOST=127.0.0.1:11436 ollama stop qwen2.5:3b`, verify that
`/api/ps` shows an empty model list, then repeat the same synthetic warmup.
This clears cross-arm context reuse before timing the graph arm.

```sh
services/api/.venv/bin/python tests/e2e/p10_g4.py --holdout holdout-v2 \
  --api-base http://127.0.0.1:8041 --output "$P10_RUN/retrieval-only.json" \
  > "$P10_RUN/retrieval-only.grader.log"

# Stop the loaded model, verify the stop, and repeat the warmup above.

services/api/.venv/bin/python tests/e2e/p10_g4.py --holdout holdout-v2 \
  --api-base http://127.0.0.1:8042 --output "$P10_RUN/graph-assisted.json" \
  > "$P10_RUN/graph-assisted.grader.log"
services/api/.venv/bin/python services/api/p10/summarize.py "$P10_RUN" \
  > "$P10_RUN/summary.json"
```

The summary records provider input and output token counts directly from
Ollama's `prompt_eval_count` and `eval_count`. It keeps cached prompt
token counts separate when Ollama reports them. Grader HTTP latency covers
the question endpoint to the response, excluding follow-up evidence checks.
Backend latency covers retrieval through validation. Provider durations are
in nanoseconds. Percentiles use nearest rank. Guard and no-context
abstentions have no provider token measurement. The warmup is separate from
the graded distributions. [Ollama chat API](https://docs.ollama.com/api/chat)

## Results from November 20, 2026

The uncommitted `ashin/api/p10-model` candidate was based on refreshed
`5719a3707bd27483820b55f1438a7b3ff5ca8cd2`. The four-file SHA-256 manifest
for the API entry point, extractive wrapper, model code, and frozen grader
matched before and after both runs. Its SHA-256 was
`2d8dd6785b6ca07f31a966a2549262e0e7e17132ebdf884332bf3f22ffac9aaf`.
PostgreSQL 18.7 held 56 imported synthetic versions with 38 Support grants.
Both arms used Ollama 0.40.16, Qwen2.5 3B Q4_K_M, model manifest digest
`357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`,
and prompt `p10-spans-v1` on a Linux host with an Intel Core Ultra 9 185H,
22 logical CPUs and 30.8 GiB RAM. Ollama reported zero VRAM in use.

| Frozen grader result | Retrieval-only | Graph-assisted |
| --- | ---: | ---: |
| All cases passed | 40/48 | 39/48 |
| Refreshed holdout cases passed | 13/16 | 12/16 |
| Questions passed | 20/28 | 19/28 |
| Refreshed holdout questions passed | 7/10 | 6/10 |
| G4 abstention cases with the expected status and reason | 2/6 | 2/6 |
| All expected abstentions, including permission cases | 2/8 | 2/8 |
| Exactly supported emitted claims | 59/59 | 56/56 |
| Broken citations across the full suite | 0/143 | 0/143 |
| Permission leak cases | 0/48 | 0/48 |
| Masked direct evidence probes passed | 35/35 | 35/35 |

Both arms passed 19 paired questions and missed eight. Retrieval alone
passed one additional question. The graph arm admitted selected or promoted
graph passages on 15 questions, and the returned excerpts differed on 12
questions across the two arms. Shared pre-inference guards produced the
two correct G4 abstentions. The model answered all four remaining G4
abstention cases in each arm. These responses had valid citations but did
not establish the requested answer. The requirement is at least five
strict abstentions out of six.

| Warm live calls with provider usage | Retrieval-only | Graph-assisted |
| --- | ---: | ---: |
| Calls with real input and output token counts | 26 | 26 |
| Usable selections returned by the provider | 26 | 25 |
| Invalid model selections | 0 | 1 |
| Provider failures | 0 | 0 |
| Prompt tokens p50 / p95 | 850 / 960 | 735 / 886 |
| Cached prompt tokens p50 / p95 | 110 / 111 | 110 / 111 |
| Generated tokens p50 / p95 | 9 / 14 | 9 / 13 |
| Question HTTP latency p50 / p95 | 10.129 s / 11.416 s | 9.539 s / 11.418 s |
| Maximum question HTTP latency | 11.555 s | 12.005 s |

The two guards did not call the provider. The single invalid graph
selection fell back to insufficient evidence. The table includes its
measured usage. Cold synthetic warmups took 3.777 s and 3.687 s,
respectively, and used 152 prompt tokens and six generated tokens each.
The first graph pass reused cached prefixes from the retrieval sweep. It
had a 4.987 s median HTTP time and 412 median cached prompt tokens. Clearing
the runner cache and repeating the same warmup before the graph sweep
brought median cached prompt counts to 110 in both arms. The repeated
graph sweep changed selections on six questions and reproduced every
pass/fail outcome. These measurements cover direct HTTP on one CPU host.

A separate live rerun with the feature unset scored 44/48 overall and 12/16
on the refreshed holdout, with 6/6 strict abstentions, 35/35 masked direct
probes, zero observed permission leaks, and 0/114 broken citations.
Keep the local model modes experimental and use the default extractive
answerer for the existing demo. G5 remains open. Reserved questions, labels,
and case-level disagreements stayed in private scratch storage outside Git.

The backend suite passed all 57 tests using
`AIGNITE_TEST_DATABASE_URL` with `python -m pytest -q` from
`services/api`. Ruff lint and format checks passed. The documented OpenAPI
validation command passed 47 examples. The worktree passed
`git diff --check` and
`python3 scripts/check_ownership.py --owner backend-api --base origin/main --worktree`.

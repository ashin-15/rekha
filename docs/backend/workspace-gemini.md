# Workspace AI providers

Ask Rekha displays qualified source excerpts. Knowledge Hub samples an
indexed version and displays up to five cited highlights. A deployment can
enable Groq for every authenticated workspace and use paid Gemini as a
fallback. Ask Rekha returns to local extraction when cloud providers are
unavailable. Each provider receives the question and the authorized excerpts
needed for the request.

The authenticated `GET /v1/ai/status` endpoint reports the first configured
answer route for the caller. This is configuration, not a provider health
check; an individual question identifies the method actually used when known.
Experimental local answering is not routed for personal workspace owners. See
the [local model comparison](p10-model-comparison.md) and [semantic search
setup](vector-search.md) for operator configuration.

## Enable a deployment

To make Groq the default, set `AIGNITE_GROQ_AVAILABLE=true` and `GROQ_API_KEY`
on the API service. The default Groq model is `openai/gpt-oss-120b`. Existing
and new signed-in workspaces use the deployment key automatically. Groq
quota cooldown applies across workspaces sharing that key.

For deployment-wide paid Gemini, set `AIGNITE_GEMINI_AVAILABLE=true`,
`AIGNITE_GEMINI_DEPLOYMENT_PAID_CONFIRMED=true`, and the paid Google AI keys
`GEMINI_API_KEY1` and `GEMINI_API_KEY2` on the API. Keep the encryption key
configured for personal workspace keys. Use `GEMINI_PROJECT_NUMBER1` and
`GEMINI_PROJECT_NUMBER2` when known. Shared deployment keys stay in the API
environment. The default model is `gemini-3.6-flash`. When both providers are
enabled, Rekha tries Groq first. An opted-in personal Gemini pool takes
precedence over the shared Gemini pool for that workspace.

### Optional personal Gemini keys

1. Apply migration `014_workspace_gemini` with the normal migration command.
2. Generate a Fernet key with `python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'` in the API environment. Save the output directly to the API service's private environment as `AIGNITE_GEMINI_ENCRYPTION_KEY`. Keep an access-controlled backup. Existing ciphertext requires the same encryption key to decrypt.
3. Set `AIGNITE_GEMINI_AVAILABLE=true` on the API and restart that service. `AIGNITE_GEMINI_MODEL` optionally overrides the default. After a model change, retest the saved keys before they can serve requests.
4. Sign in to a personal workspace, open **Settings → AI**, add and test one or more paid Gemini authorization keys, then enable sharing. Rekha tests the key on a fixed synthetic prompt. The person adding the key confirms active billing in Google AI Studio.

The workspace settings store encrypted keys. The web app and ingestion worker
require no Gemini environment values. For rotation, add and test the
replacement before removing the old key. Revoking a key at Google stops that
key independently of Rekha. Disabling Gemini in the workspace, or setting
`AIGNITE_GEMINI_AVAILABLE=false` and restarting the API, stops new requests.
The Gemini deployment switch leaves saved keys available for removal. To turn
off deployment-wide Groq, set `AIGNITE_GROQ_AVAILABLE=false` on the API and restart it.

## Release checks

Run the Gemini API suite against a disposable PostgreSQL instance.

```sh
cd services/api
AIGNITE_TEST_DATABASE_URL=postgresql://localhost:5432/rekha_disposable uv run --locked pytest -q tests/test_gemini.py
```

Compare the selected model against local extraction on the P10 cases before
using real documents. Run the live provider smoke with two paid keys and
synthetic sources. Record coverage, abstentions, citation correctness,
permission boundaries, median and p95 latency, fallback rate, and token usage.
API logs report the operation, model, elapsed time, attempt count, outcome,
and token counts without prompt or completion text.

The optional comparison uses the same development and refreshed holdout
questions in both arms. It seeds disposable personal workspaces for
Engineering and Support, applies their fixture grants, and reports aggregate
results. Use `GEMINI_API_KEY1` and `GEMINI_API_KEY2` from an untracked local
env file. If you know the project numbers, also set `GEMINI_PROJECT_NUMBER1`
and `GEMINI_PROJECT_NUMBER2`. The evaluation treats an unknown pair as
sharing a single quota. Use keys from actively billed projects.

```sh
cd services/api
AIGNITE_TEST_DATABASE_URL=postgresql://localhost:5432/rekha_disposable \
  AIGNITE_GEMINI_EVAL=live uv run --locked --env-file ../../.env.local \
  pytest -q -s tests/test_gemini_evaluation.py
```

Run with `AIGNITE_GEMINI_EVAL=baseline` for local extraction alone or
`AIGNITE_GEMINI_EVAL=stub` to check the evaluation and two-key routing without
a live provider. Use `AIGNITE_GEMINI_EVAL=combined` with both providers'
keys for the deployment route. The Gemini-only evaluation stops if a key fails its probe or the
concurrent two-key smoke test fails.

### Initial Gemini-only evaluation

The extractive baseline passed 24 of 28 P10 questions and all eight expected
abstentions, with 22 resolved citations and zero unsupported claims or
permission leaks. The local stub passed the concurrent two-key smoke and
exercised the comparison harness.

Both configured keys returned HTTP 200 for Gemini 3.6 Flash model metadata.
Both returned `temporarily_unavailable` in Rekha's live generation probes.
A separate synthetic generation completed in 35.8 seconds, beyond the
then-configured 15-second provider budget. The live P10 comparison stopped at
the probe gate. With the new 60-second Gemini budget, subsequent structured
probes completed in 26.9 and 27.4 seconds.

### Combined deployment verification

The live Groq-to-Gemini comparison passed 24 of 28 P10 questions and all
eight expected abstentions. All 22 citations resolved, with zero permission
leaks and unsupported claims. Groq handled 21 requests and Gemini handled
seven. Median response latency was 735 ms and p95 was 24.4 seconds.

A fresh Neon Auth account on the configured live database had both providers
available without personal keys. The browser imported a synthetic document,
opened cited Knowledge Hub highlights, and opened an exact-version citation
from Ask Rekha.

Concurrency and cooldown state are local to each API process. A process
permits up to eight active provider calls and two per workspace. Keys under
one Google Cloud project share its quota. Review project usage in AI Studio
before increasing workload or adding API replicas.

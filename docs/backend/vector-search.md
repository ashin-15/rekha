# Local vector search setup

From `services/api`, install optional CPU dependencies and provision the model
before starting API and worker. Choose an immutable model directory outside Git.
Provisioning needs internet access; runtime uses only that directory, with remote
model code disabled.

```sh
uv sync --locked --extra semantic
uv run --locked --extra semantic python - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(
    'sentence-transformers/all-MiniLM-L6-v2',
    revision='1110a243fdf4706b3f48f1d95db1a4f5529b4d41',
    local_dir='/tmp/aignite-models/minilm',
    allow_patterns=['*.json', '*.txt', 'model.safetensors'],
)
PY
export AIGNITE_EMBEDDING_MODEL_PATH=/tmp/aignite-models/minilm
export AIGNITE_SEMANTIC_ENABLED=true
export AIGNITE_EMBEDDING_BATCH_SIZE=16
export AIGNITE_SEMANTIC_MIN_SIMILARITY=0.35
uv run --locked --extra semantic python -m p03.db
uv run --locked --extra semantic python -m p04.backfill
```

Set `DATABASE_URL` as described in the [backend setup](README.md), and provision
`public.vector` as described in the [migration guide](../../services/api/migrations/README.md)
before migration/backfill. Backfill exits unsuccessfully if the model or vector
storage is absent. `--once` processes one bounded batch; rerunning resumes
missing work. The regular worker also retries missing chunks. Lexical ingestion
and search need only `uv sync --locked`.

The adapter fingerprints model files and encoding policy. Provision a new
directory for model changes, restart API and workers with that same directory,
and rerun backfill. Keep model directories immutable while processes run.
Text beyond the model token limit is split into windows; their embeddings are
averaged and normalized while original evidence spans remain intact. Inference
runs on CPU; optional runtime dependencies exceed the model weights in size.

References: [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
and [offline loading](https://sbert.net/docs/package_reference/sentence_transformer/model.html).

VEC-03 adds exact cosine query retrieval fused with full-text and trigram ranks
using RRF (k=60). Permission filtering precedes scoring. Models must match the
stored fingerprint; missing or mismatched embeddings cannot supply semantic
matches. Setting `AIGNITE_SEMANTIC_ENABLED=false`, omitting the local model, or
missing vector storage preserves lexical search. The similarity threshold is
configurable between 0 and 1 and defaults to 0.35. It is a retrieval threshold,
not a factual-confidence score. RRF provides ranking; a separate reranker and
approximate index are deferred pending evaluation.

The hybrid pipeline also fuses a bounded graph evidence ranking. It uses only
accepted, currently effective relationships from the permission-filtered graph,
with at most two hops per seed, eight seed entities, 100 visited node/scope
pairs and 200 expanded edges. It never crosses environments through shared
team nodes. Each hop's evidence is reauthorized before traversal, and final
citations repeat visibility checks. Disabled or unavailable semantic setup
retains the original lexical pipeline. A graph-read failure retains the other
rankings. The underlying visible-graph snapshot remains demo-scale; these
traversal bounds do not establish enterprise-scale snapshot performance.

Synthetic embedding, ingestion and lifecycle checks passed 18 cases. Another
22 hybrid/retrieval checks passed, including permissions, exact citations and
lexical fallback. Real-model qualification follows in integrated verification.

# Local vector search setup

From `services/api`, install optional CPU dependencies and provision the model
before starting API and worker. Choose an immutable model directory outside Git.
Provisioning needs internet access; runtime uses only that directory, with remote
model code disabled.

```sh
uv sync --locked --extra semantic
uv run --locked --extra semantic hf download sentence-transformers/all-MiniLM-L6-v2 \
  --revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 \
  --local-dir /tmp/aignite-models/minilm \
  --include '*.json' '*.txt' 'model.safetensors'
export AIGNITE_EMBEDDING_MODEL_PATH=/tmp/aignite-models/minilm
export AIGNITE_SEMANTIC_ENABLED=true
export AIGNITE_EMBEDDING_BATCH_SIZE=16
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

VEC-02 provides indexing; query retrieval follows in VEC-03. Synthetic embedding,
ingestion and lifecycle checks passed 18 cases. Real-model and end-to-end
retrieval qualification are pending the integrated verification task.

CREATE TABLE chunk_embeddings (
    chunk_id uuid PRIMARY KEY REFERENCES evidence_chunks(id) ON DELETE CASCADE,
    model_id text NOT NULL,
    embedding public.vector(384) NOT NULL,
    embedded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

COMMENT ON TABLE chunk_embeddings IS
    'Derived local embeddings; model_id identifies exact model files and encoding policy.';

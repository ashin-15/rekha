ALTER TABLE graph_assertions ADD COLUMN model_proposal boolean NOT NULL DEFAULT false;

CREATE TABLE edge_proposal_configuration (
    single_row boolean PRIMARY KEY DEFAULT true CHECK (single_row),
    model text NOT NULL
);

CREATE TABLE edge_proposal_jobs (
    version_id uuid PRIMARY KEY REFERENCES source_versions(id) ON DELETE CASCADE,
    model text NOT NULL,
    state text NOT NULL DEFAULT 'pending'
        CHECK (state IN ('pending', 'succeeded', 'failed', 'skipped')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3),
    lease_token uuid,
    lease_until timestamptz,
    ready_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    proposals integer NOT NULL DEFAULT 0,
    invalid integer NOT NULL DEFAULT 0,
    duplicates integer NOT NULL DEFAULT 0,
    inserted integer NOT NULL DEFAULT 0,
    calls jsonb NOT NULL DEFAULT '[]',
    skipped_without_call integer NOT NULL DEFAULT 0,
    CHECK ((lease_token IS NULL) = (lease_until IS NULL))
);

CREATE INDEX edge_proposal_pending ON edge_proposal_jobs (model, ready_at, version_id)
    WHERE state = 'pending';

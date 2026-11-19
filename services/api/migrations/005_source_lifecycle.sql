ALTER TABLE documents ADD COLUMN deleted_at timestamptz;

CREATE TABLE deletion_jobs (
    id uuid PRIMARY KEY,
    workspace text NOT NULL,
    principal_id text NOT NULL,
    document_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    lease_token uuid,
    lease_until timestamptz,
    attempts integer NOT NULL DEFAULT 0,
    CHECK ((lease_token IS NULL) = (lease_until IS NULL))
);

CREATE INDEX available_deletion_jobs ON deletion_jobs (created_at, id)
    WHERE finished_at IS NULL;

CREATE TABLE deletion_items (
    job_id uuid NOT NULL REFERENCES deletion_jobs(id),
    content_hash text NOT NULL CHECK (content_hash ~ '^[a-f0-9]{64}$'),
    state text NOT NULL CHECK (state IN ('pending', 'succeeded', 'failed')),
    error_code text,
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (job_id, content_hash),
    CHECK ((error_code IS NOT NULL) = (state = 'failed'))
);

CREATE TABLE documents (
    id uuid PRIMARY KEY,
    workspace text NOT NULL,
    family text NOT NULL,
    source_key text NOT NULL,
    active_version_id uuid,
    UNIQUE (workspace, family, source_key)
);

CREATE TABLE document_grants (
    document_id uuid NOT NULL REFERENCES documents(id),
    principal_id text NOT NULL,
    PRIMARY KEY (document_id, principal_id)
);

CREATE TABLE source_versions (
    id uuid PRIMARY KEY,
    ordinal bigint GENERATED ALWAYS AS IDENTITY,
    document_id uuid NOT NULL REFERENCES documents(id),
    content_hash text NOT NULL CHECK (content_hash ~ '^[a-f0-9]{64}$'),
    format text NOT NULL CHECK (format IN ('text', 'markdown', 'export_json')),
    title text NOT NULL,
    source_url text,
    source_updated_at timestamptz,
    canonical_text text,
    indexed_at timestamptz,
    UNIQUE (document_id, id),
    UNIQUE (document_id, content_hash),
    CHECK ((canonical_text IS NULL) = (indexed_at IS NULL))
);

ALTER TABLE documents ADD FOREIGN KEY (id, active_version_id)
    REFERENCES source_versions(document_id, id);

CREATE TABLE evidence_chunks (
    id uuid PRIMARY KEY,
    version_id uuid NOT NULL REFERENCES source_versions(id),
    start_char integer NOT NULL CHECK (start_char >= 0),
    end_char integer NOT NULL CHECK (end_char > start_char),
    start_line integer NOT NULL CHECK (start_line >= 1),
    end_line integer NOT NULL CHECK (end_line >= start_line),
    UNIQUE (version_id, start_char, end_char)
);

CREATE TABLE ingestion_jobs (
    id uuid PRIMARY KEY,
    workspace text NOT NULL,
    principal_id text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    lease_token uuid,
    lease_until timestamptz,
    attempts integer NOT NULL DEFAULT 0,
    CHECK ((lease_token IS NULL) = (lease_until IS NULL))
);

CREATE INDEX available_ingestion_jobs ON ingestion_jobs (created_at, id)
    WHERE finished_at IS NULL;

CREATE TABLE ingestion_items (
    job_id uuid NOT NULL REFERENCES ingestion_jobs(id),
    input_index integer NOT NULL CHECK (input_index >= 0),
    version_id uuid REFERENCES source_versions(id),
    state text NOT NULL CHECK (state IN ('pending', 'unchanged', 'succeeded', 'failed')),
    error_code text,
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (job_id, input_index),
    CHECK ((error_code IS NOT NULL) = (state = 'failed')),
    CHECK (version_id IS NOT NULL OR state = 'failed')
);

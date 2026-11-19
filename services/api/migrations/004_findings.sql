CREATE TABLE document_claims (
    chunk_id uuid PRIMARY KEY REFERENCES evidence_chunks(id),
    subject_entity_id text NOT NULL,
    property text,
    value text,
    environment text CHECK (environment IN ('production', 'staging', 'sandbox')),
    effective_from timestamptz,
    effective_to timestamptz,
    review_due_at timestamptz,
    CHECK (effective_from IS NULL OR effective_to IS NULL OR effective_from < effective_to),
    CHECK (
        (property IS NOT NULL AND value IS NOT NULL AND environment IS NOT NULL)
        OR (property IS NULL AND value IS NULL AND review_due_at IS NOT NULL)
    )
);

CREATE INDEX document_claims_by_subject
    ON document_claims (subject_entity_id, property, environment);

CREATE TABLE issue_reviews (
    id uuid PRIMARY KEY,
    issue_id text NOT NULL,
    workspace text NOT NULL,
    issue_kind text NOT NULL CHECK (issue_kind IN ('conflict', 'freshness', 'edge_review')),
    issue_snapshot jsonb NOT NULL,
    reviewer_id text NOT NULL,
    decision text NOT NULL CHECK (decision IN ('accept', 'reject')),
    reason text NOT NULL CHECK (length(reason) BETWEEN 1 AND 1000),
    reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (workspace, issue_id)
);

CREATE INDEX issue_reviews_by_workspace_time
    ON issue_reviews (workspace, reviewed_at, issue_id);

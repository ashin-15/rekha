CREATE TABLE workspace_gemini_settings (
    workspace text PRIMARY KEY,
    enabled boolean NOT NULL DEFAULT false,
    revision bigint NOT NULL DEFAULT 0
);

CREATE TABLE workspace_gemini_keys (
    id uuid PRIMARY KEY,
    workspace text NOT NULL REFERENCES workspace_gemini_settings(workspace),
    label text NOT NULL,
    project_number text NOT NULL,
    encrypted_key bytea NOT NULL,
    paid_confirmed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    health text NOT NULL DEFAULT 'untested'
        CHECK (health IN ('untested', 'healthy', 'invalid', 'temporarily_unavailable')),
    tested_model text
);
CREATE INDEX workspace_gemini_key_pool ON workspace_gemini_keys (workspace, id);

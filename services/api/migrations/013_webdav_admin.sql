CREATE TABLE webdav_connectors (
    workspace text PRIMARY KEY,
    collection text NOT NULL,
    encrypted_credentials bytea NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE webdav_runs (
    id uuid PRIMARY KEY,
    workspace text NOT NULL REFERENCES webdav_connectors(workspace),
    operation text NOT NULL CHECK (operation IN ('test', 'sync')),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'succeeded', 'failed')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz
);
CREATE UNIQUE INDEX webdav_one_queued_run ON webdav_runs (workspace) WHERE status = 'queued';
CREATE INDEX webdav_runs_recent ON webdav_runs (workspace, created_at DESC, id DESC);

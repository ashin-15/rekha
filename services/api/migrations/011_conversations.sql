CREATE TABLE conversations (
    id uuid PRIMARY KEY,
    workspace text NOT NULL,
    principal_id text NOT NULL,
    title text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    turn_count integer NOT NULL DEFAULT 0 CHECK (turn_count BETWEEN 0 AND 100)
);

CREATE INDEX conversations_owner_recent
    ON conversations (workspace, principal_id, updated_at DESC, id DESC);

CREATE TABLE conversation_turns (
    id uuid PRIMARY KEY,
    conversation_id uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    ordinal integer NOT NULL CHECK (ordinal BETWEEN 1 AND 100),
    question text NOT NULL,
    answer jsonb NOT NULL,
    context_evidence uuid[] NOT NULL DEFAULT '{}',
    UNIQUE (conversation_id, ordinal)
);

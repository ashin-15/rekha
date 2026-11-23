CREATE TABLE related_work (
    chunk_id uuid NOT NULL REFERENCES evidence_chunks(id) ON DELETE CASCADE,
    type text NOT NULL,
    entity_id text NOT NULL,
    api_entity_id text NOT NULL DEFAULT '',
    PRIMARY KEY (chunk_id, type, entity_id, api_entity_id),
    CHECK (
        (type IN ('consumes_api', 'provides_api') AND api_entity_id <> '')
        OR (type IN ('ticket_context', 'decision_context') AND api_entity_id = '')
    )
);

CREATE INDEX related_work_entity ON related_work (entity_id);
CREATE INDEX related_work_api ON related_work (api_entity_id) WHERE api_entity_id <> '';

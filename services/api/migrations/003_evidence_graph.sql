ALTER TABLE evidence_chunks ADD COLUMN searchable boolean NOT NULL DEFAULT true;

CREATE TABLE graph_assertions (
    chunk_id uuid NOT NULL REFERENCES evidence_chunks(id),
    from_entity jsonb NOT NULL,
    relation text NOT NULL CHECK (relation IN (
        'depends_on', 'owned_by', 'maintained_by', 'documents', 'part_of'
    )),
    to_entity jsonb NOT NULL,
    environment text NOT NULL CHECK (environment IN ('production', 'staging', 'sandbox')),
    effective_from timestamptz,
    effective_to timestamptz,
    review_status text NOT NULL CHECK (review_status IN ('open', 'accepted', 'rejected')),
    CHECK (effective_from < effective_to),
    PRIMARY KEY (chunk_id, relation)
);

CREATE TABLE graph_aliases (
    chunk_id uuid NOT NULL REFERENCES evidence_chunks(id),
    entity_id text NOT NULL,
    alias text NOT NULL CHECK (length(alias) > 0),
    PRIMARY KEY (chunk_id, entity_id, alias)
);

ALTER TABLE source_versions DROP CONSTRAINT source_versions_format_check;
ALTER TABLE source_versions ADD CHECK (
    format IN ('text', 'markdown', 'export_json', 'backstage_yaml')
);

ALTER TABLE evidence_chunks ADD COLUMN field_path text;

CREATE TABLE catalog_entities (
    version_id uuid NOT NULL REFERENCES source_versions(id) ON DELETE CASCADE,
    entity_id text NOT NULL,
    entity jsonb NOT NULL,
    PRIMARY KEY (version_id, entity_id)
);

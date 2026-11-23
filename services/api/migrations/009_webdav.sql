ALTER TABLE documents ADD COLUMN desired_version_id uuid;
ALTER TABLE documents ADD CONSTRAINT documents_desired_version_fk
    FOREIGN KEY (id, desired_version_id) REFERENCES source_versions(document_id, id);

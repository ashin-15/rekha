CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public;

ALTER TABLE evidence_chunks ADD COLUMN search_terms tsvector;

CREATE FUNCTION index_evidence_chunk() RETURNS trigger
LANGUAGE plpgsql
SET search_path FROM CURRENT
AS $$
BEGIN
    SELECT to_tsvector('pg_catalog.english', substring(
        v.canonical_text FROM NEW.start_char + 1 FOR NEW.end_char - NEW.start_char
    ))
    INTO NEW.search_terms
    FROM source_versions v WHERE v.id = NEW.version_id;
    RETURN NEW;
END
$$;

CREATE TRIGGER index_evidence_chunk
BEFORE INSERT ON evidence_chunks
FOR EACH ROW EXECUTE FUNCTION index_evidence_chunk();

UPDATE evidence_chunks c
SET search_terms = to_tsvector('pg_catalog.english', substring(
    v.canonical_text FROM c.start_char + 1 FOR c.end_char - c.start_char
))
FROM source_versions v WHERE v.id = c.version_id;

ALTER TABLE evidence_chunks ALTER COLUMN search_terms SET NOT NULL;

CREATE INDEX document_grants_by_principal
    ON document_grants (principal_id, document_id);

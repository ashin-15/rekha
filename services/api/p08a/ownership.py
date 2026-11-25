from datetime import datetime
from uuid import UUID

from p03.catalog import InvalidSnapshot, InvalidYaml, parse
from p03.config import Principal, Settings
from p03.db import connect

# Evaluate ownership against the active workspace before applying the caller's
# grants. The final result contains only system evidence the caller can open.
WORKSPACE_OWNERSHIP = """
WITH active AS MATERIALIZED (
    SELECT id, active_version_id FROM documents
    WHERE workspace = %(workspace)s AND deleted_at IS NULL AND active_version_id IS NOT NULL
),
assertions AS MATERIALIZED (
    SELECT d.id AS document_id, a.*
    FROM active d
    JOIN evidence_chunks c ON c.version_id = d.active_version_id
    JOIN graph_assertions a ON a.chunk_id = c.id
    WHERE a.environment = 'production' AND a.review_status = 'accepted'
      AND (a.effective_from IS NULL OR a.effective_from <= %(now)s)
      AND (a.effective_to IS NULL OR a.effective_to > %(now)s)
),
owned AS (
    SELECT DISTINCT a.from_entity->>'id' AS entity_id
    FROM assertions a
    WHERE a.relation = 'owned_by' AND a.to_entity->>'kind' = 'team'
)
"""

ASSERTION_GAPS = (
    WORKSPACE_OWNERSHIP
    + """
, known AS (
    SELECT a.document_id, a.chunk_id, endpoint.entity
    FROM assertions a
    CROSS JOIN LATERAL (VALUES (a.from_entity), (a.to_entity)) endpoint(entity)
    WHERE endpoint.entity->>'kind' = 'system'
      AND endpoint.entity->>'environment' = 'production'
)
SELECT DISTINCT ON (k.entity->>'id')
       k.entity->>'id' AS entity_id, k.entity->>'name' AS entity_name, k.chunk_id
FROM known k
JOIN document_grants g ON g.document_id = k.document_id AND g.principal_id = %(principal)s
LEFT JOIN owned o ON o.entity_id = k.entity->>'id'
WHERE o.entity_id IS NULL
ORDER BY k.entity->>'id', k.chunk_id
"""
)

CATALOG_GAPS = (
    WORKSPACE_OWNERSHIP
    + """
, eligible AS (
    SELECT d.active_version_id AS version_id, array_agg(e.entity_id) AS entity_ids
    FROM active d
    JOIN document_grants g ON g.document_id = d.id AND g.principal_id = %(principal)s
    JOIN catalog_entities e ON e.version_id = d.active_version_id
    LEFT JOIN owned o ON o.entity_id = e.entity_id
    WHERE o.entity_id IS NULL AND e.entity->>'kind' = 'system'
      AND e.entity->>'environment' = 'production'
    GROUP BY d.active_version_id
)
SELECT v.canonical_text, e.entity_ids, chunks.spans
FROM eligible e
JOIN source_versions v ON v.id = e.version_id
CROSS JOIN LATERAL (
    SELECT jsonb_agg(jsonb_build_array(c.id, c.start_char, c.end_char)
                    ORDER BY c.end_char - c.start_char, c.id) AS spans
    FROM evidence_chunks c WHERE c.version_id = e.version_id
) chunks
WHERE chunks.spans IS NOT NULL
ORDER BY v.id
"""
)


def visible_ownership_gaps(settings: Settings, principal: Principal, now: datetime):
    params = {"workspace": principal.workspace, "principal": principal.id, "now": now}
    with connect(settings) as conn, conn.transaction():
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        findings = {
            row["entity_id"]: row
            for row in conn.execute(ASSERTION_GAPS, params).fetchall()
        }
        for row in conn.execute(CATALOG_GAPS, params):
            try:
                snapshot = parse(row["canonical_text"])
            except (InvalidSnapshot, InvalidYaml):
                continue
            eligible = set(row["entity_ids"]) - findings.keys()
            for ref, entity in snapshot.entities.items():
                if entity["id"] not in eligible:
                    continue
                start, end = snapshot.name_spans[ref]
                chunk = next(
                    (
                        chunk_id
                        for chunk_id, left, right in row["spans"]
                        if left <= start and end <= right
                    ),
                    None,
                )
                if chunk is not None:
                    findings[entity["id"]] = {
                        "entity_id": entity["id"],
                        "entity_name": entity["name"],
                        "chunk_id": UUID(chunk),
                    }
    return list(findings.values())

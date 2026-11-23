import json
from datetime import UTC, datetime
from hmac import compare_digest, digest
from secrets import token_bytes

from p03.config import Principal, Settings
from p03.db import connect
from p03.intake import IntakeError
from p06.graph import VISIBLE_GRAPH

CURSOR_KEY = token_bytes(32)

# Evaluate entity and source visibility in the same statement snapshot.
VISIBLE_RELATED_WORK = f"""
WITH graph AS ({VISIBLE_GRAPH}),
entities AS MATERIALIZED (
    SELECT from_entity->>'id' AS id FROM graph WHERE from_entity IS NOT NULL
    UNION
    SELECT to_entity->>'id' FROM graph WHERE to_entity IS NOT NULL
),
visible_work AS (
    SELECT r.type, r.entity_id, r.api_entity_id, c.id, d.id AS document_id, v.title
    FROM related_work r
    JOIN evidence_chunks c ON c.id = r.chunk_id
    JOIN source_versions v ON v.id = c.version_id
    JOIN documents d ON d.id = v.document_id AND d.active_version_id = v.id
    JOIN document_grants g ON g.document_id = d.id
    WHERE (r.entity_id = %(root)s OR r.api_entity_id = %(root)s)
      AND g.principal_id = %(principal)s AND d.workspace = %(workspace)s
      AND d.deleted_at IS NULL
      AND c.end_char <= char_length(v.canonical_text)
      AND EXISTS (SELECT 1 FROM entities WHERE id = r.entity_id)
      AND (r.api_entity_id = '' OR EXISTS (SELECT 1 FROM entities WHERE id = r.api_entity_id))
)
SELECT w.* FROM entities e LEFT JOIN visible_work w ON true
WHERE e.id = %(root)s
ORDER BY w.type COLLATE "C", w.id
"""


def list_related_work(
    settings: Settings, principal: Principal, root: str, limit: int, cursor: str | None
) -> dict:
    with connect(settings) as conn:
        rows = conn.execute(
            VISIBLE_RELATED_WORK,
            {
                "root": root,
                "principal": principal.id,
                "workspace": principal.workspace,
                "as_of": datetime.now(UTC),
                "include_grants": False,
                "historical": False,
                "review": False,
                "origin_kind": None,
            },
        ).fetchall()
    if not rows:
        raise IntakeError(404)

    items = []
    for row in rows:
        if row["id"] is None:
            continue
        item = {"type": row["type"], "evidence_id": f"ev_{row['id'].hex}"}
        if row["api_entity_id"]:
            item.update(
                component_entity_id=row["entity_id"], api_entity_id=row["api_entity_id"]
            )
        else:
            item.update(document_id=str(row["document_id"]), title=row["title"])
        items.append(item)

    credential = (
        settings.engineering_credential
        if principal.can_ingest
        else settings.support_credential
    )
    scope = json.dumps(
        [principal.workspace, principal.id, credential, root, limit, items]
    ).encode()

    def signature(offset: int) -> str:
        return digest(CURSOR_KEY, scope + str(offset).encode(), "sha256").hex()

    start = 0
    if cursor is not None:
        raw, _, signed = cursor.partition(".")
        if not raw.isascii() or not raw.isdecimal() or len(raw) > 10:
            raise IntakeError(422)
        start = int(raw)
        if not 0 < start < len(items) or not compare_digest(
            signed.encode(), signature(start).encode()
        ):
            raise IntakeError(422)
    end = start + limit
    return {
        "entity_id": root,
        "items": items[start:end],
        "next_cursor": f"{end}.{signature(end)}" if end < len(items) else None,
    }

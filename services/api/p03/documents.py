from uuid import UUID

from p03.config import Principal, Settings
from p03.db import connect
from p03.source_origin import ORIGIN_BY_KIND


def list_documents(
    settings: Settings, principal: Principal, limit: int, cursor: UUID | None
) -> dict:
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT d.id, d.family, d.source_key, d.active_version_id,
                   coalesce(active.title, latest.title) AS title,
                   coalesce(active.format, latest.format) AS format,
                   active.indexed_at, attempt.state
            FROM document_grants g
            JOIN documents d ON d.id = g.document_id
            LEFT JOIN source_versions active ON active.id = d.active_version_id
            JOIN LATERAL (
                SELECT v.id, v.title, v.format
                FROM source_versions v
                WHERE v.document_id = d.id
                  AND (d.desired_version_id IS NULL OR v.id = d.desired_version_id)
                ORDER BY v.ordinal DESC LIMIT 1
            ) latest ON true
            LEFT JOIN LATERAL (
                SELECT i.state
                FROM source_versions v
                JOIN ingestion_items i ON i.version_id = v.id
                JOIN ingestion_jobs j ON j.id = i.job_id
                WHERE v.document_id = d.id
                  AND (d.desired_version_id IS NULL OR v.id = latest.id)
                ORDER BY j.created_at DESC, j.id DESC LIMIT 1
            ) attempt ON true
            WHERE g.principal_id = %s AND d.workspace = %s AND d.deleted_at IS NULL
              AND (d.family NOT LIKE 'webdav:%%' OR active.id IS NOT NULL)
              AND (%s::uuid IS NULL OR d.id > %s::uuid)
            ORDER BY d.id LIMIT %s
            """,
            (principal.id, principal.workspace, cursor, cursor, limit + 1),
        ).fetchall()
    items = []
    for row in rows[:limit]:
        connector = row["family"].startswith("webdav:")
        kind = row["family"] if row["format"] == "export_json" else row["format"]
        managed = principal.can_ingest and not connector
        state = row["state"]
        status = (
            "indexing"
            if state == "pending"
            else "failed"
            if state == "failed"
            else "indexed"
            if row["active_version_id"]
            else "unavailable"
        )
        items.append(
            {
                "id": str(row["id"]),
                "title": row["title"],
                "source_key": row["source_key"],
                "origin": "webdav" if connector else ORIGIN_BY_KIND[kind],
                "active_version_id": (
                    str(row["active_version_id"]) if row["active_version_id"] else None
                ),
                "indexed_at": row["indexed_at"],
                "status": status,
                "can_delete": managed,
                "replacement_format": (
                    row["format"] if managed and kind in ("markdown", "text") else None
                ),
            }
        )
    return {
        "items": items,
        "next_cursor": items[-1]["id"] if len(rows) > limit else None,
    }

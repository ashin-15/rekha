from datetime import UTC, datetime
from uuid import UUID, uuid4

from psycopg import Connection
from psycopg.rows import DictRow

from p03 import blobs
from p03.config import Principal, Settings
from p03.db import connect
from p03.intake import IntakeError, Source, source_failure


def queue(
    settings: Settings,
    principal: Principal,
    sources: list[Source],
    rejections: list[dict],
) -> UUID:
    job_id = uuid4()
    prepared = [(source, source.content_hash) for source in sources]

    with connect(settings) as conn:
        for digest in sorted({digest for _, digest in prepared}):
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (digest,))
        for source, digest in prepared:
            blobs.put(settings.source_storage, digest, source.raw)
        conn.execute(
            "INSERT INTO ingestion_jobs (id, workspace, principal_id) VALUES (%s, %s, %s)",
            (job_id, principal.workspace, principal.id),
        )
        # Consistent document lock order across concurrent export requests.
        for source, digest in sorted(
            prepared, key=lambda item: (item[0].family, item[0].key)
        ):
            identity = (principal.workspace, source.family, source.key)
            created = conn.execute(
                """
                INSERT INTO documents (id, workspace, family, source_key)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (workspace, family, source_key) DO NOTHING
                RETURNING id
                """,
                (uuid4(), *identity),
            ).fetchone()
            if created:
                document_id = created["id"]
                conn.execute(
                    "INSERT INTO document_grants (document_id, principal_id) VALUES (%s, %s)",
                    (document_id, principal.id),
                )
            else:
                document = conn.execute(
                    """
                    SELECT d.id FROM documents d
                    JOIN document_grants g ON g.document_id = d.id
                    WHERE (d.workspace, d.family, d.source_key) = (%s, %s, %s)
                      AND g.principal_id = %s
                      AND d.deleted_at IS NULL
                    FOR UPDATE OF d FOR KEY SHARE OF g
                    """,
                    (*identity, principal.id),
                ).fetchone()
                if document is None:
                    raise IntakeError(403)
                document_id = document["id"]

            enqueue_version(conn, job_id, document_id, source, digest)
        for rejection in rejections:
            conn.execute(
                """
                INSERT INTO ingestion_items (job_id, input_index, state, error_code)
                VALUES (%s, %s, 'failed', %s)
                """,
                (job_id, rejection["input_index"], rejection["code"]),
            )
    return job_id


def enqueue_version(
    conn: Connection[DictRow],
    job_id: UUID,
    document_id: UUID,
    source: Source,
    digest: str,
) -> UUID:
    version = conn.execute(
        """
        INSERT INTO source_versions (
            id, document_id, content_hash, format, title, source_url, source_updated_at
        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (document_id, content_hash) DO NOTHING
        RETURNING id
        """,
        (
            uuid4(),
            document_id,
            digest,
            source.format,
            source.title,
            source.source_url,
            source.source_updated_at,
        ),
    ).fetchone()
    if version is None:
        version = conn.execute(
            "SELECT id FROM source_versions WHERE document_id = %s AND content_hash = %s",
            (document_id, digest),
        ).fetchone()
        assert version is not None
    conn.execute(
        """
        INSERT INTO ingestion_items (job_id, input_index, version_id, state)
        VALUES (%s, %s, %s, 'pending')
        """,
        (job_id, source.input_index, version["id"]),
    )
    return version["id"]


def _timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def read_job(settings: Settings, principal: Principal, job_id: UUID) -> dict | None:
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT j.created_at, i.updated_at, j.attempts,
                   i.input_index, i.version_id, i.state, i.error_code
            FROM ingestion_jobs j
            JOIN ingestion_items i ON i.job_id = j.id
            LEFT JOIN source_versions v ON v.id = i.version_id
            LEFT JOIN document_grants g ON g.document_id = v.document_id AND g.principal_id = %s
            WHERE j.id = %s AND j.workspace = %s AND j.principal_id = %s
              AND (i.version_id IS NULL OR g.document_id IS NOT NULL)
            ORDER BY i.input_index
            """,
            (principal.id, job_id, principal.workspace, principal.id),
        ).fetchall()

    if not any(row["version_id"] is not None for row in rows):
        return None
    job = rows[0]
    counts = {
        "total": len(rows),
        **{
            state: sum(row["state"] == state for row in rows)
            for state in ("unchanged", "succeeded", "failed")
        },
    }
    if any(row["state"] == "pending" for row in rows):
        status = "running" if job["attempts"] else "queued"
    elif counts["failed"]:
        status = "partial_failure" if counts["failed"] < counts["total"] else "failed"
    else:
        status = "succeeded"

    return {
        "id": str(job_id),
        "kind": "ingestion",
        "status": status,
        "counts": counts,
        "errors": [
            source_failure(row["input_index"], row["error_code"])
            for row in rows
            if row["error_code"] is not None
        ],
        "created_at": _timestamp(job["created_at"]),
        "updated_at": _timestamp(max(row["updated_at"] for row in rows)),
    }


def recent_failed_ingestions(settings: Settings, principal: Principal) -> list[dict]:
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT j.id, max(i.updated_at) AS updated_at,
                   count(*) FILTER (WHERE i.state = 'failed') AS failed_items
            FROM ingestion_jobs j
            JOIN ingestion_items i ON i.job_id = j.id
            LEFT JOIN source_versions v ON v.id = i.version_id
            LEFT JOIN document_grants g
              ON g.document_id = v.document_id AND g.principal_id = j.principal_id
            WHERE j.workspace = %s AND j.principal_id = %s
              AND (i.version_id IS NULL OR g.document_id IS NOT NULL)
            GROUP BY j.id
            HAVING count(i.version_id) > 0
               AND bool_or(i.state = 'failed') AND NOT bool_or(i.state = 'pending')
            ORDER BY max(i.updated_at) DESC, j.id DESC
            LIMIT 10
            """,
            (principal.workspace, principal.id),
        ).fetchall()
    return [
        {
            "id": str(row["id"]),
            "updated_at": _timestamp(row["updated_at"]),
            "failed_items": row["failed_items"],
        }
        for row in rows
    ]

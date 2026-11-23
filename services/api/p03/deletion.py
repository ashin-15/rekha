from datetime import UTC, datetime
from uuid import UUID, uuid4

from psycopg import Connection
from psycopg.rows import DictRow

from p03 import blobs
from p03.config import Principal, Settings
from p03.db import connect
from p03.intake import IntakeError

LEASE_SECONDS = 30
MAX_ATTEMPTS = 3


def queue_deletion(settings: Settings, principal: Principal, document_id: UUID) -> UUID:
    with connect(settings) as conn, conn.transaction():
        document = conn.execute(
            """
                SELECT d.id FROM documents d
                JOIN document_grants g ON g.document_id = d.id
                WHERE d.id = %s AND d.workspace = %s AND g.principal_id = %s
                  AND d.deleted_at IS NULL
                FOR UPDATE OF d
                """,
            (document_id, principal.workspace, principal.id),
        ).fetchone()
        if document is None:
            raise IntakeError(404)
        if not principal.can_ingest:
            raise IntakeError(403)

        return enqueue_deletion(conn, principal, document_id)


def enqueue_deletion(
    conn: Connection[DictRow], principal: Principal, document_id: UUID
) -> UUID:
    job_id = uuid4()
    conn.execute(
        """
            UPDATE documents
            SET deleted_at = clock_timestamp(), active_version_id = NULL, desired_version_id = NULL
            WHERE id = %s
            """,
        (document_id,),
    )
    conn.execute(
        """
            INSERT INTO deletion_jobs (id, workspace, principal_id, document_id)
            VALUES (%s, %s, %s, %s)
            """,
        (job_id, principal.workspace, principal.id, document_id),
    )
    conn.execute(
        """
            INSERT INTO deletion_items (job_id, content_hash, state)
            SELECT %s, content_hash, 'pending'
            FROM source_versions WHERE document_id = %s
            ON CONFLICT DO NOTHING
            """,
        (job_id, document_id),
    )
    return job_id


def _timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def read_deletion_job(
    settings: Settings, principal: Principal, job_id: UUID
) -> dict | None:
    with connect(settings) as conn:
        row = conn.execute(
            """
            SELECT j.created_at, j.finished_at, j.attempts,
                   i.state, i.error_code, i.updated_at
            FROM deletion_jobs j
            LEFT JOIN deletion_items i ON i.job_id = j.id
            WHERE j.id = %s AND j.workspace = %s AND j.principal_id = %s
            ORDER BY i.content_hash
            """,
            (job_id, principal.workspace, principal.id),
        ).fetchall()
    if not row:
        return None

    job = row[0]
    total = len(row)
    succeeded = sum(item["state"] == "succeeded" for item in row)
    failed = sum(item["state"] == "failed" for item in row)
    if job["finished_at"] is None:
        status = "running" if job["attempts"] else "queued"
    else:
        status = "failed" if failed else "succeeded"
    return {
        "id": str(job_id),
        "kind": "deletion",
        "status": status,
        "counts": {
            "total": total,
            "unchanged": 0,
            "succeeded": succeeded,
            "failed": failed,
        },
        "errors": [
            {
                "input_index": index,
                "code": item["error_code"],
                "message": "The source cleanup could not be completed.",
            }
            for index, item in enumerate(row)
            if item["error_code"] is not None
        ],
        "created_at": _timestamp(job["created_at"]),
        "updated_at": _timestamp(
            max(item["updated_at"] or job["created_at"] for item in row)
        ),
    }


def claim_deletion(settings: Settings):
    token = uuid4()
    with connect(settings) as conn:
        conn.execute(
            """
            WITH exhausted AS (
                SELECT id FROM deletion_jobs
                WHERE finished_at IS NULL AND attempts >= %s
                  AND lease_until <= clock_timestamp()
                ORDER BY id FOR UPDATE SKIP LOCKED
            ), closed AS (
                UPDATE deletion_jobs j
                SET lease_token = NULL, lease_until = NULL,
                    finished_at = clock_timestamp()
                FROM exhausted WHERE j.id = exhausted.id RETURNING j.id
            )
            UPDATE deletion_items i
            SET state = 'failed', error_code = 'indexing_failed',
                updated_at = clock_timestamp()
            FROM closed WHERE i.job_id = closed.id AND i.state <> 'succeeded'
            """,
            (MAX_ATTEMPTS,),
        )
        row = conn.execute(
            """
            WITH candidate AS (
                SELECT id FROM deletion_jobs
                WHERE finished_at IS NULL AND attempts < %s
                  AND (lease_until IS NULL OR lease_until <= clock_timestamp())
                ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED
            )
            UPDATE deletion_jobs j
            SET lease_token = %s, lease_until = clock_timestamp() + %s * interval '1 second',
                attempts = attempts + 1
            FROM candidate WHERE j.id = candidate.id RETURNING j.id
            """,
            (MAX_ATTEMPTS, token, LEASE_SECONDS),
        ).fetchone()
    if row is None:
        return None
    from p03.worker import Lease

    return Lease(row["id"], token, "deletion")


def process_deletion(settings: Settings, lease) -> None:
    with connect(settings) as conn, conn.transaction():
        job = conn.execute(
            """
            SELECT document_id, attempts FROM deletion_jobs
            WHERE id = %s AND lease_token = %s
              AND lease_until > clock_timestamp()
            FOR UPDATE
            """,
            (lease.job_id, lease.token),
        ).fetchone()
        if job is None:
            return
        hashes = conn.execute(
            """
            SELECT content_hash FROM deletion_items
            WHERE job_id = %s AND state <> 'succeeded'
            ORDER BY content_hash
            """,
            (lease.job_id,),
        ).fetchall()
        for row in hashes:
            conn.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))",
                (row["content_hash"],),
            )

        document_id = job["document_id"]
        evidence_ids = conn.execute(
            """
            SELECT c.id FROM evidence_chunks c
            JOIN source_versions v ON v.id = c.version_id
            WHERE v.document_id = %s
            """,
            (document_id,),
        ).fetchall()
        evidence_refs = [f"ev_{row['id'].hex}" for row in evidence_ids]
        if evidence_refs:
            conn.execute(
                """
                UPDATE issue_reviews
                SET issue_snapshot = jsonb_build_object('redacted', true)
                WHERE issue_snapshot::text LIKE ANY(%s)
                """,
                ([f"%{evidence_id}%" for evidence_id in evidence_refs],),
            )
        conn.execute(
            "DELETE FROM ingestion_items WHERE version_id IN "
            "(SELECT id FROM source_versions WHERE document_id = %s)",
            (document_id,),
        )
        conn.execute(
            "DELETE FROM graph_assertions WHERE chunk_id IN "
            "(SELECT c.id FROM evidence_chunks c JOIN source_versions v "
            "ON v.id = c.version_id WHERE v.document_id = %s)",
            (document_id,),
        )
        conn.execute(
            "DELETE FROM graph_aliases WHERE chunk_id IN "
            "(SELECT c.id FROM evidence_chunks c JOIN source_versions v "
            "ON v.id = c.version_id WHERE v.document_id = %s)",
            (document_id,),
        )
        conn.execute(
            "DELETE FROM document_claims WHERE chunk_id IN "
            "(SELECT c.id FROM evidence_chunks c JOIN source_versions v "
            "ON v.id = c.version_id WHERE v.document_id = %s)",
            (document_id,),
        )
        conn.execute(
            "DELETE FROM evidence_chunks WHERE version_id IN "
            "(SELECT id FROM source_versions WHERE document_id = %s)",
            (document_id,),
        )
        conn.execute(
            "DELETE FROM document_grants WHERE document_id = %s", (document_id,)
        )
        conn.execute(
            "UPDATE documents SET active_version_id = NULL WHERE id = %s",
            (document_id,),
        )
        conn.execute(
            "DELETE FROM source_versions WHERE document_id = %s", (document_id,)
        )
        conn.execute("DELETE FROM documents WHERE id = %s", (document_id,))

        for row in hashes:
            content_hash = row["content_hash"]
            shared = conn.execute(
                "SELECT 1 FROM source_versions WHERE content_hash = %s LIMIT 1",
                (content_hash,),
            ).fetchone()
            try:
                if shared is None:
                    blobs.delete(settings.source_storage, content_hash)
            except OSError:
                conn.execute(
                    """
                    UPDATE deletion_items SET state = 'failed',
                        error_code = 'indexing_failed', updated_at = clock_timestamp()
                    WHERE job_id = %s AND content_hash = %s
                    """,
                    (lease.job_id, content_hash),
                )
            else:
                conn.execute(
                    """
                    UPDATE deletion_items SET state = 'succeeded', error_code = NULL,
                        updated_at = clock_timestamp()
                    WHERE job_id = %s AND content_hash = %s
                    """,
                    (lease.job_id, content_hash),
                )

        remaining = conn.execute(
            "SELECT 1 FROM deletion_items WHERE job_id = %s AND state <> 'succeeded' LIMIT 1",
            (lease.job_id,),
        ).fetchone()
        complete = remaining is None or job["attempts"] >= MAX_ATTEMPTS
        conn.execute(
            """
            UPDATE deletion_jobs
            SET finished_at = CASE WHEN %s THEN clock_timestamp() ELSE NULL END,
                lease_token = NULL, lease_until = NULL
            WHERE id = %s AND lease_token = %s
            """,
            (complete, lease.job_id, lease.token),
        )

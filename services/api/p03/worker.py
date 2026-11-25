import argparse
import json
import logging
import time
from bisect import bisect_left
from dataclasses import dataclass
from uuid import UUID, uuid4

import psycopg

from p03 import blobs, catalog
from p03.config import Settings
from p03.db import connect
from p03.intake import canonical_text, valid_text
from p03.source_origin import SOURCE_KIND_SQL
from p06.index import index_catalog, index_version
from p06.related_index import index_related

LEASE_SECONDS = 30
MAX_ATTEMPTS = 3
CHUNK_SIZE = 1200
LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Lease:
    job_id: UUID
    token: UUID
    kind: str = "ingestion"


def claim(settings: Settings) -> Lease | None:
    token = uuid4()
    with connect(settings) as conn:
        # Expired jobs at the retry cap terminate even if no new jobs are queued.
        conn.execute(
            """
            WITH exhausted AS (
                SELECT id FROM ingestion_jobs
                WHERE finished_at IS NULL AND attempts >= %s AND lease_until <= clock_timestamp()
                ORDER BY id FOR UPDATE SKIP LOCKED
            ), closed AS (
                UPDATE ingestion_jobs j
                SET lease_token = NULL, lease_until = NULL,
                    finished_at = clock_timestamp()
                FROM exhausted WHERE j.id = exhausted.id RETURNING j.id
            )
            UPDATE ingestion_items i SET state = 'failed', error_code = 'indexing_failed',
                                         updated_at = clock_timestamp()
            FROM closed WHERE i.job_id = closed.id AND i.state = 'pending'
            """,
            (MAX_ATTEMPTS,),
        )
        row = conn.execute(
            """
            WITH candidate AS (
                SELECT id FROM ingestion_jobs
                WHERE finished_at IS NULL AND attempts < %s
                  AND (lease_until IS NULL OR lease_until <= clock_timestamp())
                ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED
            )
            UPDATE ingestion_jobs j
            SET lease_token = %s, lease_until = clock_timestamp() + %s * interval '1 second',
                attempts = attempts + 1
            FROM candidate WHERE j.id = candidate.id RETURNING j.id
            """,
            (MAX_ATTEMPTS, token, LEASE_SECONDS),
        ).fetchone()
    return Lease(row["id"], token) if row else None


def _renew(conn: psycopg.Connection, lease: Lease) -> bool:
    return bool(
        conn.execute(
            """
            UPDATE ingestion_jobs SET lease_until = clock_timestamp() + %s * interval '1 second'
            WHERE id = %s AND lease_token = %s AND lease_until > clock_timestamp()
            """,
            (LEASE_SECONDS, lease.job_id, lease.token),
        ).rowcount
    )


def _extract(settings: Settings, row: dict) -> str:
    raw = blobs.read(settings.source_storage, row["content_hash"]).decode("utf-8")
    text = canonical_text(
        json.loads(raw)["text"] if row["format"] == "export_json" else raw
    )
    if not valid_text(text):
        raise ValueError("Source contains no indexable text")
    return text


def _chunk_spans(text: str) -> list[tuple[int, int, int, int]]:
    newlines = [index for index, char in enumerate(text) if char == "\n"]
    spans = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            split = max(
                text.rfind(delimiter, start + CHUNK_SIZE // 2, end)
                for delimiter in ("\n", " ")
            )
            if split != -1:
                end = split + 1
        segment = text[start:end]
        if segment.strip():
            first = start + len(segment) - len(segment.lstrip())
            last = start + len(segment.rstrip())
            spans.append(
                (
                    first,
                    last,
                    bisect_left(newlines, first) + 1,
                    bisect_left(newlines, last) + 1,
                )
            )
        start = end
    return spans


def _save(
    settings: Settings,
    lease: Lease,
    row: dict,
    text: str | None,
    spans: list[tuple[int, int, int, int]],
    snapshot: catalog.Snapshot | None = None,
) -> bool:
    with connect(settings) as conn:
        if not _renew(conn, lease):
            return False
        document = conn.execute(
            """
            SELECT id, active_version_id, family,
                   (to_jsonb(documents)->>'desired_version_id')::uuid AS desired_version_id,
                   (to_jsonb(documents)->>'deleted_at')::timestamptz AS deleted_at
            FROM documents WHERE id = %s FOR NO KEY UPDATE
            """,
            (row["document_id"],),
        ).fetchone()
        if document is None:
            return False
        # Read after obtaining the document lock in case another job activated this version.
        version = conn.execute(
            "SELECT indexed_at FROM source_versions WHERE id = %s",
            (row["id"],),
        ).fetchone()
        assert version is not None
        error = None
        if document["deleted_at"] is not None:
            state = "failed"
            error = "indexing_failed"
        elif version["indexed_at"] is not None:
            state = "unchanged"
        elif text is None:
            state = "failed"
            error = "indexing_failed"
        else:
            conn.execute(
                """
                UPDATE source_versions SET canonical_text = %s, indexed_at = clock_timestamp()
                WHERE id = %s
                """,
                (text, row["id"]),
            )
            if snapshot is not None:
                index_catalog(conn, row["id"], snapshot, {span[:2] for span in spans})
                exact_spans = {
                    (item.start_char, item.end_char) for item in snapshot.assertions
                }
                spans = [span for span in spans if span[:2] not in exact_spans]
            with conn.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO evidence_chunks
                        (id, version_id, start_char, end_char, start_line, end_line)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    [(uuid4(), row["id"], *span) for span in spans],
                )
            if snapshot is None:
                index_version(conn, row["id"], text)
            index_related(conn, row["id"], row["source_kind"], text, snapshot)
            active = conn.execute(
                "SELECT ordinal FROM source_versions WHERE id = %s",
                (document["active_version_id"],),
            ).fetchone()
            should_activate = (
                document["desired_version_id"] == row["id"]
                if document["family"].startswith("webdav:")
                else active is None or row["ordinal"] > active["ordinal"]
            )
            if should_activate:
                conn.execute(
                    "UPDATE documents SET active_version_id = %s WHERE id = %s",
                    (row["id"], document["id"]),
                )
            state = "succeeded"
        conn.execute(
            """
            UPDATE ingestion_items SET state = %s, error_code = %s, updated_at = clock_timestamp()
            WHERE job_id = %s AND input_index = %s AND state = 'pending'
            """,
            (state, error, lease.job_id, row["input_index"]),
        )
    return True


def process(settings: Settings, lease: Lease) -> None:
    if lease.kind == "deletion":
        from p03.deletion import process_deletion

        process_deletion(settings, lease)
        return

    with connect(settings) as conn:
        rows = conn.execute(
            f"""
            SELECT v.id, v.document_id, v.ordinal, v.content_hash, v.format,
                   v.indexed_at, i.input_index, ({SOURCE_KIND_SQL}) AS source_kind
            FROM ingestion_items i JOIN source_versions v ON v.id = i.version_id
            JOIN documents d ON d.id = v.document_id
            WHERE i.job_id = %s AND i.state = 'pending'
            ORDER BY i.input_index
            """,
            (lease.job_id,),
        ).fetchall()

    for row in rows:
        with connect(settings) as conn:
            if not _renew(conn, lease):
                return
        text = None
        spans = []
        snapshot = None
        if row["indexed_at"] is None:
            try:
                text = _extract(settings, row)
                spans = _chunk_spans(text)
                if row["format"] == catalog.FORMAT:
                    snapshot = catalog.parse(text)
            except (OSError, ValueError, KeyError):
                text = None
                LOGGER.warning(
                    "Unable to index source for job %s, row %s",
                    lease.job_id,
                    row["input_index"],
                )
        if not _save(settings, lease, row, text, spans, snapshot):
            return

    with connect(settings) as conn:
        conn.execute(
            """
            UPDATE ingestion_jobs
            SET finished_at = clock_timestamp(),
                lease_token = NULL, lease_until = NULL
            WHERE id = %s AND lease_token = %s AND lease_until > clock_timestamp()
            """,
            (lease.job_id, lease.token),
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Process durable Aignite ingestion jobs"
    )
    parser.add_argument(
        "--once", action="store_true", help="Claim and process at most one job"
    )
    once = parser.parse_args().once
    logging.basicConfig(level=logging.INFO)
    settings = Settings.from_env()
    from p03.webdav_admin import process_one as process_webdav
    from p06.proposal_model import Ollama
    from p06.proposals import pin_model, process_one

    model = Ollama.from_env()
    if model is not None:
        try:
            pin_model(settings, model.model)
        except ValueError as error:
            parser.error(str(error))
    next_embedding_attempt = 0.0
    while True:
        connector_run = False
        try:
            from p03.deletion import claim_deletion

            lease = claim_deletion(settings) or claim(settings)
            if lease:
                process(settings, lease)
            else:
                connector_run = process_webdav(settings)
        except psycopg.OperationalError:
            if once:
                raise
            LOGGER.warning("Worker database unavailable. Retrying.")
            lease = None
        # Ingestion/deletion commits first. Missing embeddings are a durable
        # queue derived from active chunks and are retried even on idle cycles.
        if (
            settings.semantic_enabled
            and settings.embedding_model_path
            and time.monotonic() >= next_embedding_attempt
        ):
            try:
                from p04.backfill import index_batch

                index_batch(settings)
            except (
                psycopg.Error,
                ImportError,
                OSError,
                RuntimeError,
                ValueError,
                TypeError,
            ) as error:
                LOGGER.warning("Embedding batch deferred (%s)", type(error).__name__)
                next_embedding_attempt = time.monotonic() + 30
        proposal = False
        if model is not None and (once or lease is None):
            try:
                proposal = process_one(settings, model)
            except psycopg.OperationalError:
                if once:
                    raise
                LOGGER.warning("Proposal database unavailable. Retrying.")
        if once:
            return
        if lease is None and not proposal and not connector_run:
            time.sleep(1)


if __name__ == "__main__":
    main()

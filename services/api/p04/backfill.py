"""Resumable local embedding backfill; no source locks are held during inference."""

import argparse
import logging
from uuid import UUID

from p03.config import Settings
from p03.db import connect
from p04.embeddings import DIMENSIONS, get_embedder, vector_literal

LOGGER = logging.getLogger(__name__)
# Record a tokenizer-empty chunk as processed for this model. Search excludes it.
EMPTY_EMBEDDING = "[" + ",".join(["0"] * DIMENSIONS) + "]"


def storage_ready(conn) -> bool:
    return bool(
        conn.execute("SELECT to_regclass('chunk_embeddings') AS name").fetchone()[
            "name"
        ]
    )


def index_batch(
    settings: Settings, after: UUID | None = None
) -> tuple[int, UUID | None]:
    if not settings.semantic_enabled or not settings.embedding_model_path:
        return 0, None
    with connect(settings) as conn:
        if not storage_ready(conn):
            return 0, None
    model = get_embedder(settings)
    if model is None:
        return 0, None
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT c.id, d.id AS document_id,
                   substring(v.canonical_text FROM c.start_char + 1 FOR c.end_char - c.start_char) AS quote
            FROM evidence_chunks c JOIN source_versions v ON v.id = c.version_id
            JOIN documents d ON d.active_version_id = v.id
            LEFT JOIN chunk_embeddings e ON e.chunk_id = c.id
            WHERE d.deleted_at IS NULL AND c.searchable
              AND c.end_char <= char_length(v.canonical_text)
              AND (e.model_id IS NULL OR e.model_id <> %(model)s)
              AND (%(after)s::uuid IS NULL OR c.id > %(after)s::uuid)
            ORDER BY c.id LIMIT %(batch)s
            """,
            {
                "model": model.model_id,
                "after": after,
                "batch": settings.embedding_batch_size,
            },
        ).fetchall()
    if not rows:
        return 0, None
    vectors = model.encode(
        [row["quote"] for row in rows], settings.embedding_batch_size
    )
    if len(vectors) != len(rows):
        raise ValueError("Incorrect embedding batch length")
    literals = [
        EMPTY_EMBEDDING if vector is None else vector_literal(vector)
        for vector in vectors
    ]
    saved = 0
    # Follow deletion's document-then-derived-row lock order. Serialize with
    # activation/tombstoning, and recheck current state after acquiring the lock.
    for row, vector, literal in zip(rows, vectors, literals, strict=True):
        with connect(settings) as conn:
            conn.execute(
                "SELECT id FROM documents WHERE id = %s FOR NO KEY UPDATE",
                (row["document_id"],),
            )
            written = conn.execute(
                """
                INSERT INTO chunk_embeddings (chunk_id, model_id, embedding)
                SELECT c.id, %s, %s::public.vector
                FROM evidence_chunks c JOIN documents d ON d.active_version_id = c.version_id
                WHERE c.id = %s AND c.searchable AND d.deleted_at IS NULL
                ON CONFLICT (chunk_id) DO UPDATE
                SET model_id = EXCLUDED.model_id, embedding = EXCLUDED.embedding,
                    embedded_at = clock_timestamp()
                """,
                (model.model_id, literal, row["id"]),
            ).rowcount
            if vector is not None:
                saved += written
    return saved, rows[-1]["id"]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Backfill active chunks with local embeddings"
    )
    parser.add_argument("--once", action="store_true", help="Process at most one batch")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    settings = Settings.from_env()
    with connect(settings) as conn:
        ready = storage_ready(conn)
    if not ready or get_embedder(settings) is None:
        parser.exit(
            1,
            "Local model or vector storage unavailable; provision both before backfill.\n",
        )
    after = None
    total = 0
    while True:
        count, after = index_batch(settings, after)
        total += count
        if args.once or after is None:
            break
    LOGGER.info("Backfilled %s active chunks", total)


if __name__ == "__main__":
    main()

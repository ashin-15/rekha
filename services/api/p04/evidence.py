import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import psycopg
from psycopg.rows import DictRow

from p03.config import Principal, Settings
from p03.db import connect
from p03.source_origin import ORIGIN_BY_KIND, SOURCE_KIND_SQL
from p04 import embeddings
from p04.backfill import storage_ready
from p04.fusion import reciprocal_rank_fusion
from p04.graph_context import graph_ids

LOGGER = logging.getLogger(__name__)

# Restrict rows before either scoring function sees source text. The resolve
# query uses the same predicate in a fresh transaction.
VISIBLE_CHUNKS = f"""
SELECT c.id, c.start_char, c.end_char, c.start_line, c.end_line, c.search_terms, c.field_path,
       v.id AS version_id, v.indexed_at, v.title, v.source_updated_at, v.source_url,
       v.content_hash, ({SOURCE_KIND_SQL}) AS source_kind,
       d.id AS document_id, d.family, d.source_key, c.searchable,
       substring(v.canonical_text FROM c.start_char + 1 FOR c.end_char - c.start_char) AS quote
FROM document_grants g
JOIN documents d ON d.id = g.document_id
JOIN source_versions v ON v.id = d.active_version_id
JOIN evidence_chunks c ON c.version_id = v.id
WHERE g.principal_id = %(principal)s AND d.workspace = %(workspace)s
  AND d.deleted_at IS NULL
  AND c.end_char <= char_length(v.canonical_text)
  AND (%(origin_kind)s::text IS NULL OR ({SOURCE_KIND_SQL}) = %(origin_kind)s)
"""
RANK_SQL = f"""
WITH visible AS MATERIALIZED ({VISIBLE_CHUNKS}),
query AS (
    SELECT websearch_to_tsquery('pg_catalog.english', %(words_or)s) AS terms
),
scores AS MATERIALIZED (
    SELECT id, ts_rank_cd(search_terms, query.terms, 32) AS lexical,
           public.word_similarity(%(phrase)s, quote) AS trigram,
           CASE WHEN %(stable_ties)s
                THEN ROW(family, source_key, start_char, end_char) END AS source_order
    FROM visible CROSS JOIN query WHERE searchable
),
lexical AS (
    SELECT id, row_number() OVER (ORDER BY lexical DESC, source_order, id) AS rank
    FROM scores WHERE lexical > 0 ORDER BY lexical DESC, source_order, id LIMIT %(pool)s
),
trigram AS (
    SELECT id, row_number() OVER (ORDER BY trigram DESC, source_order, id) AS rank
    FROM scores WHERE trigram >= %(min_similarity)s ORDER BY trigram DESC, source_order, id LIMIT %(pool)s
)
SELECT coalesce(lexical.id, trigram.id) AS id,
       lexical.rank AS lexical_rank, trigram.rank AS trigram_rank
FROM lexical FULL JOIN trigram USING (id)
ORDER BY coalesce(1.0 / (60 + lexical.rank), 0) + coalesce(1.0 / (60 + trigram.rank), 0) DESC,
         lexical.rank NULLS LAST, trigram.rank NULLS LAST, id
LIMIT %(fused_pool)s
"""
FOCUSED_RANK_SQL = f"""
WITH visible AS MATERIALIZED ({VISIBLE_CHUNKS}),
query AS (
    SELECT websearch_to_tsquery('pg_catalog.english', %(words_or)s) AS terms,
           websearch_to_tsquery('pg_catalog.english', %(focus_or)s) AS focus
),
scores AS MATERIALIZED (
    SELECT id, ts_rank_cd(search_terms, query.terms, 32) AS lexical,
           ts_rank_cd(search_terms, query.focus, 32) AS focus_score,
           public.word_similarity(%(phrase)s, quote) AS trigram,
           CASE WHEN %(stable_ties)s
                THEN ROW(family, source_key, start_char, end_char) END AS source_order
    FROM visible CROSS JOIN query WHERE searchable
),
lexical AS (
    SELECT id, focus_score, row_number() OVER (ORDER BY focus_score DESC, lexical DESC, source_order, id) AS rank
    FROM scores WHERE lexical > 0 ORDER BY focus_score DESC, lexical DESC, source_order, id LIMIT %(pool)s
),
trigram AS (
    SELECT id, row_number() OVER (ORDER BY trigram DESC, source_order, id) AS rank
    FROM scores WHERE trigram >= %(min_similarity)s ORDER BY trigram DESC, source_order, id LIMIT %(pool)s
)
SELECT coalesce(lexical.id, trigram.id) AS id,
       lexical.rank AS lexical_rank, trigram.rank AS trigram_rank
FROM lexical FULL JOIN trigram USING (id)
ORDER BY coalesce(lexical.focus_score, 0) DESC,
         coalesce(1.0 / (60 + lexical.rank), 0) + coalesce(1.0 / (60 + trigram.rank), 0) DESC,
         lexical.rank NULLS LAST, trigram.rank NULLS LAST, id
LIMIT %(fused_pool)s
"""
VECTOR_SQL = f"""
WITH visible AS MATERIALIZED ({VISIBLE_CHUNKS}),
distances AS MATERIALIZED (
    SELECT v.id, v.family, v.source_key, v.start_char, v.end_char,
           e.embedding OPERATOR(public.<=>) %(vector)s::public.vector AS distance
    FROM visible v JOIN chunk_embeddings e ON e.chunk_id = v.id
    WHERE v.searchable AND e.model_id = %(model)s
      AND public.vector_norm(e.embedding) > 0
)
SELECT id FROM distances WHERE distance <= %(max_distance)s
ORDER BY distance,
         CASE WHEN %(stable_ties)s THEN ROW(family, source_key, start_char, end_char) END,
         id
LIMIT %(pool)s
"""
# Attach a fresh visibility check to the IDs selected above.
RESOLVE_SQL = VISIBLE_CHUNKS + " AND c.id = ANY(%(ids)s::uuid[])"
WORD = re.compile(r"[^\W_]+", re.UNICODE)
STOPWORDS = frozenset(
    [
        "a",
        "about",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "both",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "may",
        "more",
        "must",
        "of",
        "on",
        "or",
        "our",
        "shall",
        "should",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "to",
        "too",
        "us",
        "was",
        "were",
        "what",
        "when",
        "where",
        "whether",
        "which",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    ]
)


def words(text: str) -> list[str]:
    return [word for word in WORD.findall(text.lower()) if word not in STOPWORDS]


def _timestamp(date: datetime | None) -> str | None:
    return (
        None
        if date is None
        else date.astimezone(UTC).isoformat().replace("+00:00", "Z")
    )


@dataclass(frozen=True)
class Passage:
    id: UUID
    quote: str
    title: str
    row: DictRow

    def evidence(self) -> dict:
        row = self.row
        locator = {
            "start_char": row["start_char"],
            "end_char": row["end_char"],
            "start_line": row["start_line"],
            "end_line": row["end_line"],
        }
        if row["field_path"] is not None:
            locator["field_path"] = row["field_path"]
        return {
            "id": f"ev_{self.id.hex}",
            "chunk_id": str(self.id),
            "source": {
                "document_id": str(row["document_id"]),
                "version_id": str(row["version_id"]),
                "title": self.title,
                "origin": ORIGIN_BY_KIND[row["source_kind"]],
                "source_url": row["source_url"],
                "source_updated_at": _timestamp(row["source_updated_at"]),
                "ingested_at": _timestamp(row["indexed_at"]),
                "content_sha256": row["content_hash"],
            },
            "locator": locator,
            "quote": self.quote,
        }


def ranked_ids(
    settings: Settings,
    principal: Principal,
    query: str,
    pool: int,
    *,
    stable_ties: bool = False,
    origin_kind: str | None = None,
    focus_search: bool = False,
) -> list[UUID]:
    terms = words(query)
    if not terms:
        return []
    context, separator, focus = query.partition(": ") if focus_search else ("", "", "")
    focus_terms = words(focus) if separator and words(context) else []
    with connect(settings) as conn:
        rows = conn.execute(
            FOCUSED_RANK_SQL if focus_terms else RANK_SQL,
            {
                "workspace": principal.workspace,
                "principal": principal.id,
                "words_or": " OR ".join(dict.fromkeys(terms)),
                "focus_or": " OR ".join(dict.fromkeys(focus_terms)),
                "phrase": " ".join(terms),
                "min_similarity": 0.55,
                "pool": pool,
                "fused_pool": pool * 2,
                "stable_ties": stable_ties,
                "origin_kind": origin_kind,
            },
        ).fetchall()
    lexical = [row["id"] for row in rows[:pool]]
    semantic = semantic_ids(
        settings,
        principal,
        query,
        pool,
        stable_ties=stable_ties,
        origin_kind=origin_kind,
    )
    if semantic is None:
        return lexical
    ranks = [
        [
            row["id"]
            for row in sorted(
                (row for row in rows if row[key] is not None), key=lambda row: row[key]
            )
        ]
        for key in ("lexical_rank", "trigram_rank")
    ]
    channels = [*ranks, semantic]
    seeds = reciprocal_rank_fusion(channels, min(5, pool))
    try:
        context = graph_ids(
            settings, principal, query, seeds, pool, origin_kind=origin_kind
        )
    except psycopg.Error as error:
        LOGGER.warning("Graph context unavailable (%s)", type(error).__name__)
        context = []
    return reciprocal_rank_fusion([*channels, context], pool)


def semantic_ids(
    settings: Settings,
    principal: Principal,
    query: str,
    pool: int,
    *,
    stable_ties: bool = False,
    origin_kind: str | None = None,
) -> list[UUID] | None:
    if not settings.semantic_enabled or not settings.embedding_model_path:
        return None
    try:
        with connect(settings) as conn:
            if not storage_ready(conn):
                return None
        model = embeddings.get_embedder(settings)
        if model is None:
            return None
        vector = model.encode([query], settings.embedding_batch_size)[0]
        if vector is None:
            return None
        literal = embeddings.vector_literal(vector)
        with connect(settings) as conn:
            rows = conn.execute(
                VECTOR_SQL,
                {
                    "principal": principal.id,
                    "workspace": principal.workspace,
                    "model": model.model_id,
                    "vector": literal,
                    "max_distance": 1 - settings.semantic_min_similarity,
                    "pool": pool,
                    "stable_ties": stable_ties,
                    "origin_kind": origin_kind,
                },
            ).fetchall()
        return [row["id"] for row in rows]
    except (
        psycopg.Error,
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        IndexError,
    ) as error:
        LOGGER.warning(
            "Semantic retrieval unavailable (%s); using lexical search",
            type(error).__name__,
        )
        return None


def resolve(
    settings: Settings,
    principal: Principal,
    ids: list[UUID],
    *,
    origin_kind: str | None = None,
) -> list[Passage]:
    if not ids:
        return []
    with connect(settings) as conn:
        rows = conn.execute(
            RESOLVE_SQL,
            {
                "workspace": principal.workspace,
                "principal": principal.id,
                "ids": ids,
                "origin_kind": origin_kind,
            },
        ).fetchall()
    by_id = {
        row["id"]: Passage(row["id"], row["quote"], row["title"], row) for row in rows
    }
    return [by_id[chunk_id] for chunk_id in ids if chunk_id in by_id]

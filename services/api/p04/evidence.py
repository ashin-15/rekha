import re
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from psycopg.rows import DictRow

from p03.config import Principal, Settings
from p03.db import connect

# Restrict rows before either scoring function sees source text. The resolve
# query uses the same predicate in a fresh transaction.
VISIBLE_CHUNKS = """
SELECT c.id, c.start_char, c.end_char, c.start_line, c.end_line, c.search_terms,
       v.id AS version_id, v.indexed_at, v.title, v.source_updated_at, v.source_url,
       v.content_hash, v.format, d.id AS document_id, d.family, d.source_key, c.searchable,
       substring(v.canonical_text FROM c.start_char + 1 FOR c.end_char - c.start_char) AS quote
FROM document_grants g
JOIN documents d ON d.id = g.document_id
JOIN source_versions v ON v.id = d.active_version_id
JOIN evidence_chunks c ON c.version_id = v.id
WHERE g.principal_id = %(principal)s AND d.workspace = %(workspace)s
  AND d.deleted_at IS NULL
  AND c.end_char <= char_length(v.canonical_text)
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
SELECT coalesce(lexical.id, trigram.id) AS id
FROM lexical FULL JOIN trigram USING (id)
ORDER BY coalesce(1.0 / (60 + lexical.rank), 0) + coalesce(1.0 / (60 + trigram.rank), 0) DESC,
         lexical.rank NULLS LAST, trigram.rank NULLS LAST, id
LIMIT %(pool)s
"""
# Attach a fresh visibility check to the IDs selected above.
RESOLVE_SQL = VISIBLE_CHUNKS + " AND c.id = ANY(%(ids)s::uuid[])"
ORIGINS = {
    "markdown": "markdown_upload",
    "text": "text_upload",
    "ticket": "ticket_import",
    "message": "message_import",
}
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
        return {
            "id": f"ev_{self.id.hex}",
            "chunk_id": str(self.id),
            "source": {
                "document_id": str(row["document_id"]),
                "version_id": str(row["version_id"]),
                "title": self.title,
                "origin": ORIGINS[
                    row["family"] if row["format"] == "export_json" else row["format"]
                ],
                "source_url": row["source_url"],
                "source_updated_at": _timestamp(row["source_updated_at"]),
                "ingested_at": _timestamp(row["indexed_at"]),
                "content_sha256": row["content_hash"],
            },
            "locator": {
                "start_char": row["start_char"],
                "end_char": row["end_char"],
                "start_line": row["start_line"],
                "end_line": row["end_line"],
            },
            "quote": self.quote,
        }


def ranked_ids(
    settings: Settings,
    principal: Principal,
    query: str,
    pool: int,
    *,
    stable_ties: bool = False,
) -> list[UUID]:
    terms = words(query)
    if not terms:
        return []
    with connect(settings) as conn:
        rows = conn.execute(
            RANK_SQL,
            {
                "workspace": principal.workspace,
                "principal": principal.id,
                "words_or": " OR ".join(dict.fromkeys(terms)),
                "phrase": " ".join(terms),
                "min_similarity": 0.55,
                "pool": pool,
                "stable_ties": stable_ties,
            },
        ).fetchall()
    return [row["id"] for row in rows]


def resolve(settings: Settings, principal: Principal, ids: list[UUID]) -> list[Passage]:
    if not ids:
        return []
    with connect(settings) as conn:
        rows = conn.execute(
            RESOLVE_SQL,
            {"workspace": principal.workspace, "principal": principal.id, "ids": ids},
        ).fetchall()
    by_id = {
        row["id"]: Passage(row["id"], row["quote"], row["title"], row) for row in rows
    }
    return [by_id[chunk_id] for chunk_id in ids if chunk_id in by_id]

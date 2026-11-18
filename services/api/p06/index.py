from bisect import bisect_left
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg import Connection
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb

from p06.extract import ALIASES, extract, system, without_code


def index_version(conn: Connection[DictRow], version_id: UUID, text: str) -> None:
    prose = without_code(text)
    assertions = extract(prose)
    aliases = list(ALIASES.finditer(prose))
    if not assertions and not aliases:
        return

    newlines = [offset for offset, character in enumerate(text) if character == "\n"]

    def span(start: int, end: int) -> UUID:
        chunk_id = uuid5(NAMESPACE_URL, f"aignite:span:{version_id}:{start}:{end}")
        row = conn.execute(
            """
            INSERT INTO evidence_chunks
                (id, version_id, start_char, end_char, start_line, end_line, searchable)
            VALUES (%s, %s, %s, %s, %s, %s, false)
            ON CONFLICT (version_id, start_char, end_char)
                DO UPDATE SET searchable = evidence_chunks.searchable
            RETURNING id
            """,
            (
                chunk_id,
                version_id,
                start,
                end,
                bisect_left(newlines, start) + 1,
                bisect_left(newlines, end) + 1,
            ),
        ).fetchone()
        assert row is not None
        return row["id"]

    for assertion in assertions:
        conn.execute(
            """
            INSERT INTO graph_assertions
                (chunk_id, from_entity, relation, to_entity, environment, review_status)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (chunk_id, relation) DO NOTHING
            """,
            (
                span(assertion.start, assertion.end),
                Jsonb(assertion.source.payload()),
                assertion.relation,
                Jsonb(assertion.target.payload()),
                assertion.environment,
                assertion.status,
            ),
        )

    for match in aliases:
        chunk_id = span(match.start(), match.end())
        for label in (match["left"], match["right"]):
            conn.execute(
                """
                INSERT INTO graph_aliases (chunk_id, entity_id, alias)
                VALUES (%s, %s, %s) ON CONFLICT DO NOTHING
                """,
                (chunk_id, system(label).id, match["alias"]),
            )

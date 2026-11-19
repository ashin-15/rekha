from bisect import bisect_left
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg import Connection
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb

from p06.extract import ALIASES, extract, system, without_code
from p08a.claims import extract_claims


def index_version(
    conn: Connection[DictRow],
    version_id: UUID,
    text: str,
    *,
    include_claims: bool = True,
) -> None:
    prose = without_code(text)
    assertions = extract(prose)
    aliases = list(ALIASES.finditer(prose))
    claims = extract_claims(prose) if include_claims else []
    if not assertions and not aliases and not claims:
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

    for claim in claims:
        chunk_id = span(claim.start, claim.end)
        conn.execute(
            """
            INSERT INTO document_claims
                (chunk_id, subject_entity_id, property, value, environment,
                 effective_from, effective_to, review_due_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (chunk_id) DO NOTHING
            """,
            (
                chunk_id,
                claim.subject_entity_id,
                claim.property,
                claim.value,
                claim.environment,
                claim.effective_from,
                claim.effective_to,
                claim.review_due_at,
            ),
        )

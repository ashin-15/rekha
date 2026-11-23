import re
from dataclasses import dataclass
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg import Connection
from psycopg.rows import DictRow

from p03.catalog import Snapshot

DECLARATIONS = {
    "markdown": ("Related-Decision", "decision_context"),
    "ticket": ("Related-Ticket", "ticket_context"),
}


@dataclass(frozen=True)
class Declaration:
    type: str
    entity_id: str
    api_entity_id: str
    start: int
    end: int
    start_line: int
    end_line: int
    field_path: str | None = None


def document_declarations(kind: str, text: str):
    if kind not in DECLARATIONS:
        return
    prefix, relation = DECLARATIONS[kind]
    pattern = re.compile(rf"{prefix}: ([A-Za-z0-9_-]{{1,128}})")
    start = 0
    line_number = 1
    while start < len(text):
        end = text.find("\n", start)
        if end == -1:
            end = len(text)
        match = pattern.fullmatch(text, start, end)
        if not match:
            break
        yield Declaration(relation, match[1], "", start, end, line_number, line_number)
        start = end + 1
        line_number += 1


def catalog_declarations(snapshot: Snapshot):
    for item in snapshot.related_work:
        yield Declaration(
            item.relation,
            snapshot.entities[item.source]["id"],
            snapshot.entities[item.target]["id"],
            item.start_char,
            item.end_char,
            item.start_line,
            item.end_line,
            item.field_path,
        )


def index_related(
    conn: Connection[DictRow],
    version_id: UUID,
    kind: str,
    text: str,
    snapshot: Snapshot | None,
) -> None:
    declarations = (
        catalog_declarations(snapshot)
        if snapshot is not None
        else document_declarations(kind, text)
    )
    seen = set()
    for item in declarations:
        identity = (item.type, item.entity_id, item.api_entity_id)
        if identity in seen:
            continue
        seen.add(identity)
        chunk = conn.execute(
            """
            INSERT INTO evidence_chunks (
                id, version_id, start_char, end_char, start_line, end_line, field_path, searchable
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, false)
            ON CONFLICT (version_id, start_char, end_char) DO UPDATE
            SET field_path = coalesce(evidence_chunks.field_path, excluded.field_path)
            RETURNING id
            """,
            (
                uuid5(
                    NAMESPACE_URL, f"aignite:span:{version_id}:{item.start}:{item.end}"
                ),
                version_id,
                item.start,
                item.end,
                item.start_line,
                item.end_line,
                item.field_path,
            ),
        ).fetchone()
        assert chunk is not None
        conn.execute(
            """
            INSERT INTO related_work (chunk_id, type, entity_id, api_entity_id)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT DO NOTHING
            """,
            (chunk["id"], *identity),
        )

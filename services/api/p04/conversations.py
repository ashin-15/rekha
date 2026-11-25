import re
from collections.abc import Callable
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from p03.config import Principal, Settings
from p03.db import connect
from p03.intake import IntakeError
from p04.evidence import resolve

FOLLOW_UP = re.compile(
    r"^(?:and\b|what about\b|how about\b)|\b(?:it|that system|that service|they)\b",
    re.IGNORECASE,
)
REPEAT_QUESTION = re.compile(r"^(?:and\s+)?what is it\??$", re.IGNORECASE)
MAX_TURNS = 100
PAGE_SIZE = 20


def _header(row: dict) -> dict:
    return {key: row[key] for key in ("id", "title", "updated_at")}


def list_conversations(settings: Settings, principal: Principal, offset: int) -> dict:
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT id, title, updated_at FROM conversations
            WHERE workspace = %s AND principal_id = %s
            ORDER BY updated_at DESC, id DESC LIMIT %s OFFSET %s
            """,
            (principal.workspace, principal.id, PAGE_SIZE + 1, offset),
        ).fetchall()
    return {
        "items": [_header(row) for row in rows[:PAGE_SIZE]],
        "next_offset": offset + PAGE_SIZE if len(rows) > PAGE_SIZE else None,
    }


def _read(settings: Settings, principal: Principal, thread_id: UUID):
    with connect(settings) as conn, conn.transaction():
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        thread = conn.execute(
            """
                SELECT id, title, updated_at, turn_count FROM conversations
                WHERE id = %s AND workspace = %s AND principal_id = %s
                """,
            (thread_id, principal.workspace, principal.id),
        ).fetchone()
        if thread is None:
            raise IntakeError(404)
        turns = conn.execute(
            """
                SELECT id, question, answer, context_evidence FROM conversation_turns
                WHERE conversation_id = %s ORDER BY ordinal
                """,
            (thread_id,),
        ).fetchall()
    return thread, turns


def _answer_ids(answer: dict) -> set[UUID]:
    if answer["status"] != "answered":
        return set()
    return {
        UUID(hex=item.removeprefix("ev_"))
        for item in {
            *(item["id"] for item in answer["evidence"]),
            *(item for claim in answer["claims"] for item in claim["evidence_ids"]),
        }
    }


def _required(turn: dict) -> set[UUID]:
    return _answer_ids(turn["answer"]) | set(turn["context_evidence"])


def get_conversation(settings: Settings, principal: Principal, thread_id: UUID) -> dict:
    thread, turns = _read(settings, principal, thread_id)
    required = set().union(*(_required(turn) for turn in turns))
    visible = {passage.id for passage in resolve(settings, principal, list(required))}
    return {
        **_header(thread),
        "turns": [
            {
                "id": turn["id"],
                "question": turn["question"],
                "answer": turn["answer"] if _required(turn) <= visible else None,
            }
            for turn in turns
        ],
    }


def append_turn(
    settings: Settings,
    principal: Principal,
    question: str,
    answer_question: Callable[[str], dict],
    thread_id: UUID | None = None,
) -> dict:
    question = question.strip()
    if not question:
        raise IntakeError(422)
    first = thread_id is None
    context = set()
    prompt = question
    count = 0
    if first:
        thread_id = uuid4()
    else:
        thread, turns = _read(settings, principal, thread_id)
        count = thread["turn_count"]
        if count >= MAX_TURNS:
            raise IntakeError(409)
        if turns and FOLLOW_UP.search(question):
            prior = turns[-1]
            required = _required(prior)
            if prior["answer"]["status"] == "answered" and len(
                resolve(settings, principal, list(required))
            ) == len(required):
                context = required
                available = max(
                    0, 1000 - len(question) - len("\n\nPrevious question: ")
                )
                if REPEAT_QUESTION.fullmatch(question):
                    prompt = prior["question"]
                elif available:
                    prompt = f"{question}\n\nPrevious question: {prior['question'][:available]}"
                else:
                    context = set()

    result = answer_question(prompt)
    with connect(settings) as conn:
        if first:
            conn.execute(
                """
                INSERT INTO conversations (id, workspace, principal_id, title)
                VALUES (%s, %s, %s, %s)
                """,
                (thread_id, principal.workspace, principal.id, question[:100]),
            )
        updated = conn.execute(
            """
            UPDATE conversations SET turn_count = turn_count + 1, updated_at = clock_timestamp()
            WHERE id = %s AND workspace = %s AND principal_id = %s AND turn_count = %s
            """,
            (thread_id, principal.workspace, principal.id, count),
        )
        if updated.rowcount != 1:
            raise IntakeError(409)
        conn.execute(
            """
            INSERT INTO conversation_turns
                (id, conversation_id, ordinal, question, answer, context_evidence)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (uuid4(), thread_id, count + 1, question, Jsonb(result), list(context)),
        )
    return get_conversation(settings, principal, thread_id)

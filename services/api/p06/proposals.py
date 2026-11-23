"""Durable proposal queue for the optional worker model."""

import argparse
import json
import time
from bisect import bisect_left
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from psycopg import Connection
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb

from p03.config import Settings
from p03.db import connect
from p06.extract import Assertion
from p06.proposal_model import MAX_TEXT_CHARS, ModelResult, Ollama, validate

LEASE_SECONDS = 60
MAX_ATTEMPTS = 3
ELIGIBLE = """
d.workspace = 'demo' AND d.deleted_at IS NULL
AND v.format IN ('markdown', 'text')
AND v.indexed_at IS NOT NULL
AND length(v.canonical_text) <= %(max_chars)s
"""
AUTHORIZED = """
EXISTS (SELECT 1 FROM document_grants g WHERE g.document_id = d.id)
"""


def pin_model(settings: Settings, model: str) -> None:
    with connect(settings) as conn:
        conn.execute(
            "INSERT INTO edge_proposal_configuration (model) VALUES (%s) ON CONFLICT DO NOTHING",
            (model,),
        )
        row = conn.execute("SELECT model FROM edge_proposal_configuration").fetchone()
        if row is None or row["model"] != model:
            raise ValueError(
                "Restore the original AIGNITE_EDGE_PROPOSALS_MODEL for this database, "
                "or run the new model in a fresh disposable schema."
            )


def _claim(settings: Settings, model: str) -> tuple[UUID, UUID] | None:
    token = uuid4()
    with connect(settings) as conn:
        conn.execute(
            f"""
            INSERT INTO edge_proposal_jobs (version_id, model)
            SELECT v.id, %(model)s FROM documents d
            JOIN source_versions v ON v.id = d.active_version_id
            WHERE {ELIGIBLE} AND NOT EXISTS (
                SELECT 1 FROM edge_proposal_jobs j WHERE j.version_id = v.id
            )
            ORDER BY v.ordinal LIMIT 64 FOR KEY SHARE OF v SKIP LOCKED
            ON CONFLICT DO NOTHING
            """,
            {"model": model, "max_chars": MAX_TEXT_CHARS},
        )
        conn.execute(
            """
            UPDATE edge_proposal_jobs
            SET state = 'failed', lease_token = NULL, lease_until = NULL
            WHERE state = 'pending' AND model = %s AND attempts >= %s
              AND lease_until <= clock_timestamp()
            """,
            (model, MAX_ATTEMPTS),
        )
        row = conn.execute(
            """
            WITH candidate AS (
                SELECT version_id FROM edge_proposal_jobs
                WHERE state = 'pending' AND model = %s AND attempts < %s
                  AND ready_at <= clock_timestamp()
                  AND (lease_until IS NULL OR lease_until <= clock_timestamp())
                ORDER BY ready_at, version_id LIMIT 1 FOR UPDATE SKIP LOCKED
            )
            UPDATE edge_proposal_jobs j
            SET lease_token = %s, lease_until = clock_timestamp() + %s * interval '1 second',
                attempts = attempts + 1
            FROM candidate WHERE j.version_id = candidate.version_id RETURNING j.version_id
            """,
            (model, MAX_ATTEMPTS, token, LEASE_SECONDS),
        ).fetchone()
    return (row["version_id"], token) if row is not None else None


def _source(
    conn: Connection[DictRow], version_id: UUID, *, lock: bool = False
) -> DictRow | None:
    locking = "FOR SHARE OF d" if lock else ""
    source = conn.execute(
        f"""
        SELECT v.canonical_text, d.id FROM documents d
        JOIN source_versions v ON v.id = d.active_version_id
        WHERE v.id = %(version)s AND {ELIGIBLE} AND {AUTHORIZED}
        {locking}
        """,
        {"version": version_id, "max_chars": MAX_TEXT_CHARS},
    ).fetchone()
    if lock and source is not None:
        grant = conn.execute(
            """
            SELECT 1 FROM document_grants WHERE document_id = %s
            ORDER BY principal_id LIMIT 1 FOR SHARE
            """,
            (source["id"],),
        ).fetchone()
        if grant is None:
            return None
    return source


def _reviewable(
    conn: Connection[DictRow], version_id: UUID, text: str, result: ModelResult
) -> tuple[int, int, int, int]:
    assert result.candidates is not None
    accepted: dict[tuple[int, int, str], Assertion] = {}
    conflicted = set()
    invalid = duplicates = 0
    for item in result.candidates:
        assertion = validate(text, item)
        if assertion is None:
            invalid += 1
            continue
        key = (assertion.start, assertion.end, assertion.relation)
        if key not in accepted:
            accepted[key] = assertion
        elif assertion == accepted[key]:
            duplicates += 1
        elif key not in conflicted:
            conflicted.add(key)
            invalid += 2
        else:
            invalid += 1

    inserted = 0
    breaks = [position for position, char in enumerate(text) if char == "\n"]
    for key, assertion in accepted.items():
        if key in conflicted:
            continue
        start, end, relation = key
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
                bisect_left(breaks, start) + 1,
                bisect_left(breaks, end) + 1,
            ),
        ).fetchone()
        assert row is not None
        inserted += conn.execute(
            """
            INSERT INTO graph_assertions
                (chunk_id, from_entity, relation, to_entity, environment, review_status, model_proposal)
            VALUES (%s, %s, %s, %s, %s, 'open', true)
            ON CONFLICT (chunk_id, relation) DO NOTHING
            """,
            (
                row["id"],
                Jsonb(assertion.source.payload()),
                relation,
                Jsonb(assertion.target.payload()),
                assertion.environment,
            ),
        ).rowcount
    duplicates += len(accepted) - len(conflicted) - inserted
    return len(result.candidates), invalid, duplicates, inserted


def _finish(
    settings: Settings,
    version_id: UUID,
    token: UUID,
    text: str | None,
    result: ModelResult | None,
    elapsed_ms: int,
) -> None:
    with connect(settings) as conn:
        # Lock source visibility before the job row. Physical deletion
        # removes the source and then cascades to its proposal job.
        source = _source(conn, version_id, lock=True) if text is not None else None
        job = conn.execute(
            """
            SELECT attempts FROM edge_proposal_jobs
            WHERE version_id = %s AND lease_token = %s AND lease_until > clock_timestamp()
            FOR UPDATE
            """,
            (version_id, token),
        ).fetchone()
        if job is None:
            return
        counts = (0, 0, 0, 0)
        if source is None:
            state = "skipped"
        elif result is None or result.candidates is None:
            state = "failed" if job["attempts"] >= MAX_ATTEMPTS else "pending"
        else:
            state = "succeeded"
            counts = _reviewable(conn, version_id, source["canonical_text"], result)
        calls = []
        if result is not None:
            calls.append(
                {
                    "elapsed_ms": elapsed_ms,
                    "prompt_eval_count": result.prompt_eval_count,
                    "eval_count": result.eval_count,
                    "outcome": state,
                }
            )
        conn.execute(
            """
            UPDATE edge_proposal_jobs
            SET state = %s, ready_at = clock_timestamp() + %s * interval '1 second',
                lease_token = NULL, lease_until = NULL,
                proposals = %s, invalid = %s, duplicates = %s, inserted = %s,
                calls = calls || %s, skipped_without_call = %s
            WHERE version_id = %s
            """,
            (
                state,
                2 ** job["attempts"],
                *counts,
                Jsonb(calls),
                int(result is None),
                version_id,
            ),
        )


def process_one(settings: Settings, model: Ollama) -> bool:
    lease = _claim(settings, model.model)
    if lease is None:
        return False
    version_id, token = lease
    with connect(settings) as conn:
        row = _source(conn, version_id)
    if row is None:
        _finish(settings, version_id, token, None, None, 0)
        return True
    text = row["canonical_text"]
    started = time.monotonic()
    result = model.extract(text)
    elapsed_ms = round((time.monotonic() - started) * 1000)
    _finish(settings, version_id, token, text, result, elapsed_ms)
    return True


def metrics(settings: Settings) -> dict:
    with connect(settings) as conn:
        eligible = conn.execute(
            f"""
            SELECT count(*) AS total FROM documents d
            JOIN source_versions v ON v.id = d.active_version_id
            WHERE {ELIGIBLE}
            """,
            {"max_chars": MAX_TEXT_CHARS},
        ).fetchone()
        assert eligible is not None
        jobs = conn.execute(
            """
            SELECT j.version_id::text, v.title AS source_title, j.model, j.state,
                   j.attempts, j.proposals, j.invalid, j.duplicates, j.inserted, j.calls,
                   j.skipped_without_call,
                   (j.lease_until > clock_timestamp()) IS TRUE AS active_lease,
                   j.attempts - j.skipped_without_call - jsonb_array_length(j.calls)
                       - ((j.lease_until > clock_timestamp()) IS TRUE)::integer
                       AS expired_or_interrupted_claims
            FROM edge_proposal_jobs j JOIN source_versions v ON v.id = j.version_id
            ORDER BY v.ordinal
            """
        ).fetchall()
        counts = conn.execute(
            """
            SELECT a.review_status, count(*) AS total FROM graph_assertions a
            JOIN evidence_chunks c ON c.id = a.chunk_id
            JOIN documents d ON d.active_version_id = c.version_id
            WHERE a.model_proposal AND d.deleted_at IS NULL
            GROUP BY a.review_status
            """
        ).fetchall()
    for job in jobs:
        job["reported_usage_calls"] = sum(
            call["prompt_eval_count"] is not None and call["eval_count"] is not None
            for call in job["calls"]
        )
        job["unreported_usage_calls"] = len(job["calls"]) - job["reported_usage_calls"]
    return {
        "eligible": eligible["total"],
        "jobs": jobs,
        "review_counts": {
            status: next(
                (row["total"] for row in counts if row["review_status"] == status), 0
            )
            for status in ("open", "accepted", "rejected")
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inspect local model-edge pilot metrics"
    )
    parser.add_argument("--metrics", action="store_true", required=True)
    parser.parse_args()
    print(json.dumps(metrics(Settings.from_env())))


if __name__ == "__main__":
    main()

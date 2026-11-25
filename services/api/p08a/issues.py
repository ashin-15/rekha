import base64
import json
from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest, digest
from secrets import token_bytes
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from p03.config import Principal, Settings
from p03.db import connect
from p03.intake import IntakeError
from p04.evidence import resolve
from p06.graph import snapshot
from p08a.claims import canonical_claim_subject
from p08a.ownership import visible_ownership_gaps

CURSOR_KEY = token_bytes(32)
PAGE_MAX = 100
PAGE_DEFAULT = 20
RULE_ID = {
    "conflict": "scope_overlap_v1",
    "freshness": "freshness_rules_v1",
    "edge_review": "candidate_edge_v1",
    "ownership_gap": "production_owner_missing_v1",
}
VISIBLE_CLAIMS = """
SELECT c.chunk_id, c.subject_entity_id, c.property, c.value, c.environment,
       c.effective_from, c.effective_to, c.review_due_at,
       v.id AS version_id, v.title, d.id AS document_id,
       c0.id AS evidence_id
FROM document_grants g
JOIN documents d ON d.id = g.document_id
JOIN source_versions v ON v.id = d.active_version_id
JOIN document_claims c ON c.chunk_id IN (
    SELECT ec.id FROM evidence_chunks ec WHERE ec.version_id = v.id
)
JOIN evidence_chunks c0 ON c0.id = c.chunk_id
WHERE g.principal_id = %(principal)s AND d.workspace = %(workspace)s
  AND d.deleted_at IS NULL
ORDER BY c.chunk_id
"""


def timestamp(value: datetime | None) -> str | None:
    return (
        None
        if value is None
        else value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    )


def issue_id(kind: str, identity: object) -> str:
    encoded = json.dumps([kind, identity], sort_keys=True, separators=(",", ":"))
    return f"issue_{uuid5(NAMESPACE_URL, f'aignite:issue:{encoded}').hex}"


def _scope(row: dict) -> dict:
    return {
        "environment": row["environment"],
        "effective_from": timestamp(row["effective_from"]),
        "effective_to": timestamp(row["effective_to"]),
    }


def _issue_base(kind: str, identity: object, message: str) -> dict:
    return {
        "id": issue_id(kind, identity),
        "kind": kind,
        "rule_id": RULE_ID[kind],
        "message": message,
        "review_status": "open",
        "detected_at": timestamp(datetime.now(UTC)),
    }


def _periods_overlap(left: dict, right: dict) -> bool:
    return not (
        (
            left["effective_to"] is not None
            and right["effective_from"] is not None
            and left["effective_to"] <= right["effective_from"]
        )
        or (
            right["effective_to"] is not None
            and left["effective_from"] is not None
            and right["effective_to"] <= left["effective_from"]
        )
    )


def _conflict_findings(rows: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str, str], list[dict]] = {}
    for row in rows:
        if row["property"] is not None:
            property_name, environment = row["property"], row["environment"]
            subject = canonical_claim_subject(
                row["subject_entity_id"], property_name, environment
            )
            grouped.setdefault((subject, property_name, environment), []).append(row)
    findings = []
    for (subject, property_name, environment), claims in grouped.items():
        claims.sort(key=lambda row: str(row["evidence_id"]))
        for left_index, left in enumerate(claims):
            for right in claims[left_index + 1 :]:
                if left["value"] == right["value"] or not _periods_overlap(left, right):
                    continue
                claim_rows = (left, right)
                identity = [str(row["evidence_id"]) for row in claim_rows]
                issue = _issue_base(
                    "conflict",
                    identity,
                    f"Active {environment} passages give different values for {property_name.replace('_', ' ')}.",
                )
                issue["claims"] = [
                    {
                        "subject_entity_id": subject,
                        "property": property_name,
                        "value": row["value"],
                        "scope": _scope(row),
                        "evidence_id": f"ev_{row['evidence_id'].hex}",
                    }
                    for row in claim_rows
                ]
                findings.append(issue)
    return findings


def _freshness_findings(rows: list[dict], now: datetime) -> list[dict]:
    findings = []
    for row in rows:
        if row["review_due_at"] is None or row["review_due_at"] > now:
            continue
        evidence_id = row["evidence_id"]
        issue = _issue_base(
            "freshness",
            [str(evidence_id), "review_due"],
            "This source is past its explicit review date.",
        )
        issue.update(
            {
                "rule": "review_due",
                "evidence_ids": [f"ev_{evidence_id.hex}"],
                "review_due_at": timestamp(row["review_due_at"]),
            }
        )
        findings.append(issue)
    return findings


def _superseded_findings(settings: Settings, principal: Principal) -> list[dict]:
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT d.id AS document_id, current.id AS current_version,
                   c.id AS evidence_id
            FROM document_grants g
            JOIN documents d ON d.id = g.document_id
            JOIN source_versions current ON current.id = d.active_version_id
            JOIN evidence_chunks c ON c.version_id = current.id
            WHERE g.principal_id = %s AND d.workspace = %s
              AND d.deleted_at IS NULL
              AND current.indexed_at IS NOT NULL
              AND EXISTS (
                  SELECT 1 FROM source_versions old
                  WHERE old.document_id = d.id AND old.id <> current.id
                    AND old.indexed_at IS NOT NULL
              )
            ORDER BY d.id, current.id, c.id
            """,
            (principal.id, principal.workspace),
        ).fetchall()
    by_current: dict[tuple[UUID, UUID], dict] = {}
    for row in rows:
        by_current.setdefault((row["document_id"], row["current_version"]), row)
    findings = []
    for key, row in by_current.items():
        evidence_id = row["evidence_id"]
        issue = _issue_base(
            "freshness",
            [str(key[0]), str(key[1]), "superseded"],
            "An earlier source version has been superseded by this active version.",
        )
        issue.update(
            {
                "rule": "superseded",
                "evidence_ids": [f"ev_{evidence_id.hex}"],
                "review_due_at": None,
            }
        )
        findings.append(issue)
    return findings


def _edge_findings(settings: Settings, principal: Principal) -> list[dict]:
    graph = snapshot(settings, principal, review=True)
    findings = []
    for edge in graph.edges.values():
        if edge["review_status"] != "open" or not edge["evidence_ids"]:
            continue
        issue = _issue_base(
            "edge_review",
            edge["id"],
            "Verify this proposed relationship before using it for impact analysis.",
        )
        issue["edge"] = edge
        findings.append(issue)
    for edge, source, target in graph.proposals:
        relation = {
            "depends_on": "depends on",
            "owned_by": "is owned by",
            "maintained_by": "is maintained by",
            "documents": "documents",
            "part_of": "is part of",
        }[edge["relation"]]
        issue = _issue_base(
            "edge_review",
            [edge["id"], edge["evidence_ids"]],
            f"Verify the proposed relationship: {source['name']} {relation} {target['name']}.",
        )
        issue["edge"] = edge
        findings.append(issue)
    return findings


def _reviews(
    settings: Settings, principal: Principal, ids: list[str]
) -> dict[str, str]:
    if not ids:
        return {}
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT issue_id, decision FROM issue_reviews
            WHERE workspace = %s AND issue_id = ANY(%s)
            """,
            (principal.workspace, ids),
        ).fetchall()
    return {
        row["issue_id"]: ("accepted" if row["decision"] == "accept" else "rejected")
        for row in rows
    }


def _reviewed_issue_history(settings: Settings, principal: Principal) -> list[dict]:
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT issue_snapshot, decision FROM issue_reviews
            WHERE workspace = %s ORDER BY reviewed_at, issue_id
            """,
            (principal.workspace,),
        ).fetchall()
    visible = []
    for row in rows:
        issue = row["issue_snapshot"]
        evidence_ids = _issue_evidence_ids(issue)
        chunks = []
        for evidence_id in evidence_ids:
            try:
                chunks.append(UUID(hex=evidence_id.removeprefix("ev_")))
            except ValueError:
                chunks = []
                break
        if not chunks or len(resolve(settings, principal, chunks)) != len(chunks):
            continue
        issue["review_status"] = (
            "accepted" if row["decision"] == "accept" else "rejected"
        )
        if issue["kind"] == "edge_review":
            issue["edge"]["review_status"] = issue["review_status"]
        visible.append(issue)
    return visible


def visible_claims(settings: Settings, principal: Principal) -> list[dict]:
    with connect(settings) as conn:
        return conn.execute(
            VISIBLE_CLAIMS,
            {"principal": principal.id, "workspace": principal.workspace},
        ).fetchall()


def visible_issues(
    settings: Settings, principal: Principal, now: datetime | None = None
) -> list[dict]:
    now = now or datetime.now(UTC)
    rows = visible_claims(settings, principal)
    issues = _conflict_findings(rows)
    issues.extend(_freshness_findings(rows, now))
    issues.extend(_superseded_findings(settings, principal))
    issues.extend(_edge_findings(settings, principal))
    for gap in visible_ownership_gaps(settings, principal, now):
        entity_id = gap["entity_id"]
        issue = _issue_base(
            "ownership_gap",
            entity_id,
            f"No active owner is documented for {gap['entity_name']}.",
        )
        issue.update(
            entity_id=entity_id,
            environment="production",
            evidence_ids=[f"ev_{gap['chunk_id'].hex}"],
        )
        issues.append(issue)
    current_ids = {item["id"] for item in issues}
    issues.extend(
        item
        for item in _reviewed_issue_history(settings, principal)
        if item["kind"] != "ownership_gap" and item["id"] not in current_ids
    )
    issues = _recheck_issue_evidence(settings, principal, issues)
    issues.sort(key=lambda item: item["id"])
    statuses = _reviews(settings, principal, [item["id"] for item in issues])
    for issue in issues:
        issue["review_status"] = statuses.get(issue["id"], "open")
    return issues


def _cursor_scope(
    principal: Principal,
    kind: str | None,
    status: str | None,
    limit: int,
    issues: list[dict],
) -> bytes:
    payload = json.dumps(
        [
            principal.id,
            principal.workspace,
            kind,
            status,
            limit,
            [(item["id"], item["review_status"]) for item in issues],
        ],
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return sha256(payload).digest()


def _signature(scope: bytes, offset: int) -> str:
    return digest(CURSOR_KEY, scope + str(offset).encode(), "sha256").hex()


def _encode_cursor(offset: int, scope: bytes) -> str:
    payload = f"{offset}.{_signature(scope, offset)}".encode()
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def _decode_cursor(cursor: str, scope: bytes, count: int) -> int:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        offset_text, signed = raw.split(".", 1)
        offset = int(offset_text)
    except (ValueError, UnicodeDecodeError):
        raise IntakeError(422) from None
    if (
        offset <= 0
        or offset >= count
        or not compare_digest(signed, _signature(scope, offset))
    ):
        raise IntakeError(422)
    return offset


def list_issues(
    settings: Settings,
    principal: Principal,
    kind: str | None,
    status: str | None,
    limit: int,
    cursor: str | None,
    *,
    include_ownership_gaps: bool = False,
) -> dict:
    issues = visible_issues(settings, principal)
    if kind:
        issues = [item for item in issues if item["kind"] == kind]
    elif not include_ownership_gaps:
        issues = [item for item in issues if item["kind"] != "ownership_gap"]
    if status:
        issues = [item for item in issues if item["review_status"] == status]
    scope = _cursor_scope(principal, kind, status, limit, issues)
    start = _decode_cursor(cursor, scope, len(issues)) if cursor is not None else 0
    end = min(start + limit, len(issues))
    return {
        "items": issues[start:end],
        "next_cursor": _encode_cursor(end, scope) if end < len(issues) else None,
    }


def _saved_issue(
    settings: Settings, principal: Principal, issue_id_value: str
) -> dict | None:
    with connect(settings) as conn:
        row = conn.execute(
            """
            SELECT issue_snapshot FROM issue_reviews
            WHERE workspace = %s AND issue_id = %s
            """,
            (principal.workspace, issue_id_value),
        ).fetchone()
    if row is None:
        return None
    issue = row["issue_snapshot"]
    if issue.get("redacted"):
        return None
    evidence_ids = _issue_evidence_ids(issue)
    chunk_ids = []
    for evidence_id in evidence_ids:
        try:
            chunk_ids.append(UUID(hex=evidence_id.removeprefix("ev_")))
        except ValueError:
            return None
    if len(resolve(settings, principal, chunk_ids)) != len(chunk_ids):
        return None
    return issue


def _issue_evidence_ids(issue: dict) -> list[str]:
    if issue.get("redacted"):
        return []
    if issue["kind"] == "conflict":
        return [claim["evidence_id"] for claim in issue["claims"]]
    if issue["kind"] in {"freshness", "ownership_gap"}:
        return issue["evidence_ids"]
    return issue["edge"]["evidence_ids"]


def _recheck_issue_evidence(
    settings: Settings, principal: Principal, issues: list[dict]
) -> list[dict]:
    chunks_by_issue = {}
    all_chunks = set()
    for issue in issues:
        try:
            chunks = {
                UUID(hex=value.removeprefix("ev_"))
                for value in _issue_evidence_ids(issue)
            }
        except ValueError:
            continue
        if chunks:
            chunks_by_issue[issue["id"]] = chunks
            all_chunks.update(chunks)
    visible_chunks = {
        passage.id for passage in resolve(settings, principal, list(all_chunks))
    }
    return [
        issue
        for issue in issues
        if chunks_by_issue.get(issue["id"])
        and chunks_by_issue[issue["id"]] <= visible_chunks
    ]


def review_issue(
    settings: Settings,
    principal: Principal,
    issue_id_value: str,
    decision: str,
    reason: str,
) -> dict:
    if not principal.can_ingest:
        raise IntakeError(403)
    current = next(
        (
            item
            for item in visible_issues(settings, principal)
            if item["id"] == issue_id_value
        ),
        None,
    )
    issue = current or _saved_issue(settings, principal, issue_id_value)
    if issue is None or (current is None and issue["kind"] == "ownership_gap"):
        raise IntakeError(404)
    with connect(settings) as conn:
        already_reviewed = conn.execute(
            "SELECT 1 FROM issue_reviews WHERE workspace = %s AND issue_id = %s",
            (principal.workspace, issue_id_value),
        ).fetchone()
    if already_reviewed is not None:
        raise IntakeError(409)
    evidence_ids = _issue_evidence_ids(issue)
    chunk_ids = [UUID(hex=value.removeprefix("ev_")) for value in evidence_ids]
    review_id = uuid5(NAMESPACE_URL, f"aignite:review:{issue_id_value}")
    with connect(settings) as conn:
        try:
            with conn.transaction():
                conn.execute(
                    "SELECT pg_advisory_xact_lock(hashtext(%s))",
                    (f"{principal.workspace}:{issue_id_value}",),
                )
                already_reviewed = conn.execute(
                    "SELECT 1 FROM issue_reviews WHERE workspace = %s AND issue_id = %s",
                    (principal.workspace, issue_id_value),
                ).fetchone()
                if already_reviewed is not None:
                    raise IntakeError(409)
                currently_visible = conn.execute(
                    """
                    SELECT c.id FROM evidence_chunks c
                    JOIN source_versions v ON v.id = c.version_id
                    JOIN documents d ON d.id = v.document_id
                    JOIN document_grants g ON g.document_id = d.id
                    WHERE c.id = ANY(%s::uuid[]) AND d.active_version_id = v.id
                      AND d.deleted_at IS NULL AND d.workspace = %s
                      AND g.principal_id = %s
                    ORDER BY c.id FOR SHARE OF d, g
                    """,
                    (chunk_ids, principal.workspace, principal.id),
                ).fetchall()
                if {row["id"] for row in currently_visible} != set(chunk_ids):
                    raise IntakeError(404)
                if issue["kind"] == "edge_review":
                    edge = issue["edge"]
                    scope = edge["scope"]
                    is_model_proposal = (
                        issue_id("edge_review", edge["id"]) != issue["id"]
                    )
                    rows = conn.execute(
                        """
                        UPDATE graph_assertions a
                        SET review_status = %s
                        WHERE a.chunk_id = ANY(%s::uuid[])
                          AND a.review_status = 'open'
                          AND a.model_proposal = %s
                          AND a.relation = %s
                          AND a.from_entity->>'id' = %s
                          AND a.to_entity->>'id' = %s
                          AND a.environment = %s
                          AND a.effective_from IS NOT DISTINCT FROM %s::timestamptz
                          AND a.effective_to IS NOT DISTINCT FROM %s::timestamptz
                          AND EXISTS (
                              SELECT 1 FROM evidence_chunks c
                              JOIN documents d ON d.active_version_id = c.version_id
                              JOIN document_grants g ON g.document_id = d.id
                              WHERE c.id = a.chunk_id
                                AND d.workspace = %s
                                AND g.principal_id = %s
                          )
                        RETURNING a.chunk_id
                        """,
                        (
                            "accepted" if decision == "accept" else "rejected",
                            chunk_ids,
                            is_model_proposal,
                            edge["relation"],
                            edge["from_entity_id"],
                            edge["to_entity_id"],
                            scope["environment"],
                            scope["effective_from"],
                            scope["effective_to"],
                            principal.workspace,
                            principal.id,
                        ),
                    ).fetchall()
                    if {result["chunk_id"] for result in rows} != set(chunk_ids):
                        raise IntakeError(404)
                row = conn.execute(
                    """
                    INSERT INTO issue_reviews
                        (id, issue_id, workspace, issue_kind, issue_snapshot,
                         reviewer_id, decision, reason)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING reviewed_at
                    """,
                    (
                        review_id,
                        issue_id_value,
                        principal.workspace,
                        issue["kind"],
                        Jsonb(issue),
                        principal.id,
                        decision,
                        reason,
                    ),
                ).fetchone()
        except UniqueViolation:
            raise IntakeError(409) from None
    return {
        "id": f"review_{review_id.hex}",
        "issue_id": issue_id_value,
        "reviewer_id": principal.id,
        "decision": decision,
        "reason": reason,
        "reviewed_at": timestamp(row["reviewed_at"]),
    }

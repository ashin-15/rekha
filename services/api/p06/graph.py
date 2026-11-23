import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest, digest
from secrets import token_bytes
from uuid import NAMESPACE_URL, uuid5

from p03.config import Principal, Settings
from p03.db import connect
from p03.intake import IntakeError
from p03.source_origin import SOURCE_KIND_SQL

MAX_NODES = 100
MAX_EDGES = 200
CURSOR_KEY = token_bytes(32)

# All evidence and aliases enter the snapshot through the same grant and
# active-version check. Nothing derived from a hidden row reaches traversal.
VISIBLE_GRAPH = f"""
WITH granted AS MATERIALIZED (
    SELECT d.id, d.active_version_id FROM document_grants g
    JOIN documents d ON d.id = g.document_id
    WHERE g.principal_id = %(principal)s AND d.workspace = %(workspace)s
      AND d.deleted_at IS NULL
      AND (%(origin_kind)s::text IS NULL OR EXISTS (
          SELECT 1 FROM source_versions v WHERE v.id = d.active_version_id
            AND ({SOURCE_KIND_SQL}) = %(origin_kind)s
      ))
),
visible AS MATERIALIZED (
    SELECT c.id FROM granted g JOIN evidence_chunks c ON c.version_id = g.active_version_id
)
SELECT v.id, a.from_entity, a.relation, a.to_entity, a.environment,
       a.effective_from, a.effective_to, a.review_status, NULL AS entity_id, NULL AS alias,
       a.model_proposal,
       (a.effective_from IS NULL OR a.effective_from <= %(as_of)s)
       AND (a.effective_to IS NULL OR a.effective_to > %(as_of)s) AS effective
FROM visible v
JOIN graph_assertions a ON a.chunk_id = v.id
WHERE a.review_status <> 'rejected'
  AND (NOT a.model_proposal OR a.review_status = 'accepted' OR %(review)s)
  AND (%(historical)s OR (
        (a.effective_from IS NULL OR a.effective_from <= %(as_of)s)
        AND (a.effective_to IS NULL OR a.effective_to > %(as_of)s)
  ))
UNION ALL
SELECT v.id, NULL, NULL, NULL, NULL, NULL, NULL, NULL, a.entity_id, a.alias, false, NULL
FROM visible v
JOIN graph_aliases a ON a.chunk_id = v.id
UNION ALL
SELECT g.active_version_id, e.entity, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, false, NULL
FROM granted g JOIN catalog_entities e ON e.version_id = g.active_version_id
UNION ALL
SELECT id, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, false, NULL FROM granted
WHERE %(include_grants)s
ORDER BY id
"""


def timestamp(value: datetime | None) -> str | None:
    return (
        None
        if value is None
        else value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    )


@dataclass(frozen=True)
class Snapshot:
    entities: dict[str, dict]
    edges: dict[str, dict]
    grants: list[str]
    proposals: list[tuple[dict, dict, dict]]


def snapshot(
    settings: Settings,
    principal: Principal,
    as_of: datetime | None = None,
    *,
    include_grants: bool = False,
    origin_kind: str | None = None,
    review: bool = False,
) -> Snapshot:
    with connect(settings) as conn:
        rows = conn.execute(
            VISIBLE_GRAPH,
            {
                "principal": principal.id,
                "review": review,
                "workspace": principal.workspace,
                "as_of": as_of or datetime.now(UTC),
                "include_grants": include_grants,
                "historical": as_of is not None,
                "origin_kind": origin_kind,
            },
        ).fetchall()

    grants = []
    entities = {}
    edges = {}
    proposals = []
    aliases = defaultdict(set)
    for row in rows:
        if row["entity_id"] is not None:
            aliases[row["entity_id"]].add(row["alias"])
            continue
        if row["from_entity"] is None:
            grants.append(str(row["id"]))
            continue
        source, target = row["from_entity"], row["to_entity"]
        if target is None:
            entities.setdefault(source["id"], source)
            continue
        if not row["model_proposal"] or row["review_status"] == "accepted":
            for entity in source, target:
                entities.setdefault(entity["id"], entity)
        if not row["effective"]:
            continue
        scope = {
            "environment": row["environment"],
            "effective_from": timestamp(row["effective_from"]),
            "effective_to": timestamp(row["effective_to"]),
        }
        identity = json.dumps([source["id"], row["relation"], target["id"], scope])
        edge_id = f"edge_{uuid5(NAMESPACE_URL, identity).hex}"
        candidate = {
            "id": edge_id,
            "from_entity_id": source["id"],
            "to_entity_id": target["id"],
            "relation": row["relation"],
            "scope": scope,
            "review_status": "open",
            "evidence_ids": [],
        }
        if row["model_proposal"] and review:
            if row["review_status"] == "open":
                candidate["evidence_ids"] = [f"ev_{row['id'].hex}"]
                proposals.append((candidate, source, target))
            continue
        edge = edges.setdefault(edge_id, candidate)
        status = row["review_status"]
        if status == "accepted" and edge["review_status"] == "open":
            edge["review_status"] = "accepted"
            edge["evidence_ids"].clear()
        if status == edge["review_status"]:
            edge["evidence_ids"].append(f"ev_{row['id'].hex}")

    for entity_id, entity in entities.items():
        entity["aliases"] = sorted(aliases[entity_id])
    return Snapshot(entities, dict(sorted(edges.items())), grants, proposals)


def list_entities(
    settings: Settings,
    principal: Principal,
    query: str | None,
    limit: int,
    cursor: str | None,
) -> dict:
    view = snapshot(settings, principal, include_grants=True)
    term = " ".join((query or "").casefold().split())
    visible = sorted(
        view.entities.values(), key=lambda item: (item["name"].casefold(), item["id"])
    )
    items = [
        entity
        for entity in visible
        if any(
            term in label.casefold() for label in (entity["name"], *entity["aliases"])
        )
    ]
    credential = (
        settings.engineering_credential
        if principal.can_ingest
        else settings.support_credential
    )
    scope = sha256(
        json.dumps(
            [principal.id, principal.workspace, term, limit, visible, view.grants]
        ).encode()
    ).digest()

    def signature(offset: int) -> str:
        return digest(
            CURSOR_KEY, credential.encode() + scope + str(offset).encode(), "sha256"
        ).hex()

    start = 0
    if cursor is not None:
        raw, _, signed = cursor.partition(".")
        if not raw.isascii() or not raw.isdecimal() or len(raw) > 10:
            raise IntakeError(422)
        start = int(raw)
        if not 0 < start < len(items) or not compare_digest(
            signed.encode(), signature(start).encode()
        ):
            raise IntakeError(422)

    end = start + limit
    return {
        "items": items[start:end],
        "next_cursor": f"{end}.{signature(end)}" if end < len(items) else None,
    }


def graph_limits(depth: int, reasons: set[str], max_paths: int | None = None) -> dict:
    return {
        "max_depth": depth,
        "max_nodes": MAX_NODES,
        "max_paths": max_paths,
        "truncated": bool(reasons),
        "cutoff_reasons": sorted(reasons),
    }


def neighborhood(
    settings: Settings, principal: Principal, root: str, depth: int
) -> dict:
    view = snapshot(settings, principal)
    if root not in view.entities:
        raise IntakeError(404)
    incident = defaultdict(list)
    for edge in view.edges.values():
        for entity_id in (edge["from_entity_id"], edge["to_entity_id"]):
            incident[entity_id].append(edge)

    distances = {root: 0}
    frontier = [root]
    selected = {}
    reasons = set()
    for distance in range(depth + 1):
        next_frontier = []
        for entity_id in frontier:
            for edge in incident[entity_id]:
                if edge["id"] in selected:
                    continue
                left, right = edge["from_entity_id"], edge["to_entity_id"]
                neighbor = right if left == entity_id else left
                if neighbor not in distances:
                    if distance == depth:
                        reasons.add("depth")
                        continue
                    if len(distances) == MAX_NODES:
                        reasons.add("node_limit")
                        continue
                    if len(selected) == MAX_EDGES:
                        reasons.add("edge_limit")
                        continue
                    distances[neighbor] = distance + 1
                    next_frontier.append(neighbor)
                if len(selected) == MAX_EDGES:
                    reasons.add("edge_limit")
                    continue
                selected[edge["id"]] = edge
        frontier = next_frontier

    return {
        "root_entity_id": root,
        "entities": [view.entities[key] for key in distances],
        "edges": list(selected.values()),
        "limits": graph_limits(depth, reasons),
    }

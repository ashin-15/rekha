from collections import defaultdict, deque
from datetime import datetime

from p03.config import Principal, Settings
from p03.intake import IntakeError
from p06.graph import MAX_EDGES, MAX_NODES, graph_limits, snapshot

MAX_PATHS = 10
CAVEAT = "Documented dependencies identify possible impact from available evidence."


def analyze(
    settings: Settings,
    principal: Principal,
    root: str,
    environment: str,
    as_of: str,
    max_depth: int,
) -> dict:
    view = snapshot(settings, principal, datetime.fromisoformat(as_of))
    root_entity = view.entities.get(root)
    if root_entity is None or root_entity["environment"] not in (None, environment):
        raise IntakeError(404)

    incoming = defaultdict(list)
    ownership = defaultdict(list)
    for edge in view.edges.values():
        if (
            edge["review_status"] != "accepted"
            or edge["scope"]["environment"] != environment
        ):
            continue
        if edge["relation"] == "depends_on":
            incoming[edge["to_entity_id"]].append(edge)
        elif (
            edge["relation"] == "owned_by"
            and view.entities[edge["to_entity_id"]]["kind"] == "team"
        ):
            ownership[edge["from_entity_id"]].append(edge)

    frontier = deque([([root], [])])
    paths = []
    entities = {root: root_entity}
    edges = {}
    reasons = set()
    while frontier and "path_limit" not in reasons:
        entity_ids, edge_ids = frontier.popleft()
        for edge in incoming[entity_ids[-1]]:
            dependent = edge["from_entity_id"]
            if dependent in entity_ids:
                continue
            if len(edge_ids) == max_depth:
                reasons.add("depth")
                continue
            if len(paths) == MAX_PATHS:
                reasons.add("path_limit")
                break
            if dependent not in entities and len(entities) == MAX_NODES:
                reasons.add("node_limit")
                continue
            if edge["id"] not in edges and len(edges) == MAX_EDGES:
                reasons.add("edge_limit")
                continue

            next_entities = [*entity_ids, dependent]
            next_edges = [*edge_ids, edge["id"]]
            paths.append({"entity_ids": next_entities, "edge_ids": next_edges})
            entities.setdefault(dependent, view.entities[dependent])
            edges.setdefault(edge["id"], edge)
            frontier.append((next_entities, next_edges))

    owners = {}
    for dependent in tuple(entities):
        for edge in ownership[dependent]:
            owner_id = edge["to_entity_id"]
            key = (dependent, owner_id)
            if len(owners) == MAX_NODES and key not in owners:
                reasons.add("node_limit")
                continue
            if len(entities) == MAX_NODES and owner_id not in entities:
                reasons.add("node_limit")
                continue
            entities.setdefault(owner_id, view.entities[owner_id])
            owners.setdefault(key, set()).update(edge["evidence_ids"])

    return {
        "root_entity_id": root,
        "environment": environment,
        "as_of": as_of,
        "entities": list(entities.values()),
        "edges": list(edges.values()),
        "paths": paths,
        "owners": [
            {
                "entity_id": dependent,
                "owner_entity_id": owner,
                "evidence_ids": sorted(citations),
            }
            for (dependent, owner), citations in owners.items()
        ],
        "limits": graph_limits(max_depth, reasons, MAX_PATHS),
        "caveat": CAVEAT,
    }

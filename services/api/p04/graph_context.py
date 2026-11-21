"""Bounded evidence expansion over the existing permission-filtered graph."""

import re
from collections import defaultdict, deque
from uuid import UUID

from p03.config import Principal, Settings
from p03.db import connect
from p06.graph import snapshot

ENVIRONMENTS = {"production", "staging", "sandbox"}
MAX_SEEDS = 8
MAX_VISITED = 100
MAX_EXPANDED_EDGES = 200
MAX_HOPS = 2


def _contains(text: str, label: str) -> bool:
    text = " ".join(text.casefold().split())
    label = " ".join(label.casefold().split())
    return bool(label and re.search(r"(?<!\w)" + re.escape(label) + r"(?!\w)", text))


def graph_ids(
    settings: Settings, principal: Principal, query: str, seeds: list[UUID], limit: int
) -> list[UUID]:
    from p04.evidence import VISIBLE_CHUNKS, resolve

    # Seed passage text is reauthorized before it can guide traversal.
    passages = resolve(settings, principal, seeds[:5])
    view = snapshot(settings, principal)
    environments = ENVIRONMENTS.intersection(re.findall(r"\w+", query.casefold()))
    edges = [
        edge
        for edge in view.edges.values()
        if edge["review_status"] == "accepted"
        and (not environments or edge["scope"]["environment"] in environments)
    ]
    adjacency = defaultdict(list)
    for edge in edges:
        for node in (edge["from_entity_id"], edge["to_entity_id"]):
            adjacency[node].append(edge)
    for values in adjacency.values():
        values.sort(key=lambda edge: (edge["relation"], edge["id"]))
    selected = []
    # Query names take precedence over entities merely present in retrieved text.
    for text in [query, *(passage.quote for passage in passages)]:
        for entity in sorted(
            view.entities.values(), key=lambda entity: (entity["name"], entity["id"])
        ):
            if entity["id"] not in adjacency:
                continue
            labels = [entity["name"], *entity["aliases"]]
            if entity.get("environment"):
                labels.append(entity["name"].split(" ", 1)[-1])
            if entity["id"] not in selected and any(
                _contains(text, label) for label in labels
            ):
                selected.append(entity["id"])
            if len(selected) == MAX_SEEDS:
                break
        if len(selected) == MAX_SEEDS:
            break
    queue = deque()
    for node in selected:
        scopes = sorted({edge["scope"]["environment"] for edge in adjacency[node]})
        queue.extend((node, scope, 0) for scope in scopes)
    seen, expanded, ranked = set(), set(), []
    while queue and len(seen) < MAX_VISITED and len(expanded) < MAX_EXPANDED_EDGES:
        node, scope, depth = queue.popleft()
        if (node, scope) in seen or depth >= MAX_HOPS:
            continue
        seen.add((node, scope))
        for edge in adjacency[node]:
            if edge["scope"]["environment"] != scope or edge["id"] in expanded:
                continue
            expanded.add(edge["id"])
            ids = [UUID(hex=ref.removeprefix("ev_")) for ref in edge["evidence_ids"]]
            visible = resolve(settings, principal, ids)
            visible.sort(
                key=lambda passage: (
                    passage.row["family"],
                    passage.row["source_key"],
                    passage.row["start_char"],
                    passage.row["end_char"],
                    passage.id,
                )
            )
            # A concurrent revocation cannot contribute even a traversal hop.
            if not visible:
                continue
            # A graph sentence and its containing search chunk describe the
            # same evidence. Vote for the container rather than duplicating
            # proof clauses under two IDs in downstream extractive answers.
            with connect(settings) as conn:
                containers = conn.execute(
                    f"""
                    WITH visible AS MATERIALIZED ({VISIBLE_CHUNKS})
                    SELECT coalesce(container.id, span.id) AS id
                    FROM visible span LEFT JOIN LATERAL (
                        SELECT id FROM visible candidate
                        WHERE candidate.searchable AND candidate.version_id = span.version_id
                          AND candidate.start_char <= span.start_char
                          AND candidate.end_char >= span.end_char
                        ORDER BY candidate.end_char - candidate.start_char, candidate.id LIMIT 1
                    ) container ON true
                    WHERE span.id = ANY(%(ids)s::uuid[])
                    ORDER BY span.family, span.source_key, span.start_char, span.end_char, span.id
                    """,
                    {
                        "principal": principal.id,
                        "workspace": principal.workspace,
                        "ids": [passage.id for passage in visible],
                    },
                ).fetchall()
            ranked.extend(row["id"] for row in containers if row["id"] not in ranked)
            if len(ranked) >= limit:
                return ranked[:limit]
            other = (
                edge["to_entity_id"]
                if edge["from_entity_id"] == node
                else edge["from_entity_id"]
            )
            queue.append((other, scope, depth + 1))
            if len(expanded) == MAX_EXPANDED_EDGES:
                break
    return ranked[:limit]

from types import SimpleNamespace
from uuid import UUID

import psycopg
from test_ingestion import SUPPORT
from test_retrieval import grant_support, ingest, search

from p03.config import Principal
from p03.db import connect
from p04 import backfill, evidence, graph_context

ENGINEER = Principal("engineering", can_ingest=True)
SUPPORTER = Principal("support")


def test_revoked_edges_consume_budget_without_database(monkeypatch):
    checks = []
    edges = {
        str(i): {
            "id": str(i),
            "from_entity_id": "alpha",
            "to_entity_id": str(i),
            "relation": "depends_on",
            "review_status": "accepted",
            "scope": {"environment": "production"},
            "evidence_ids": ["ev_" + UUID(int=i).hex],
        }
        for i in (1, 2)
    }
    view = SimpleNamespace(
        edges=edges,
        entities={"alpha": {"id": "alpha", "name": "Alpha", "aliases": []}},
    )

    def resolve(settings, principal, ids, *, origin_kind=None):
        if ids:
            checks.append(ids)
        return []

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query, params):
            checks.append(params["ids"])
            return SimpleNamespace(fetchall=list)

    monkeypatch.setattr(evidence, "resolve", resolve)
    monkeypatch.setattr(graph_context, "snapshot", lambda *args, **kwargs: view)
    monkeypatch.setattr(graph_context, "connect", lambda settings: Connection())
    monkeypatch.setattr(graph_context, "MAX_EXPANDED_EDGES", 1)
    assert graph_context.graph_ids(None, SUPPORTER, "Alpha", [], 10) == []
    assert checks == [[UUID(int=1)]]


def test_revoked_edge_still_consumes_expansion_budget(vector_service, monkeypatch):
    settings, client, _ = vector_service
    for key, text in (
        ("beta", "Production Alpha depends on Production Beta."),
        ("gamma", "Production Alpha depends on Production Gamma."),
    ):
        ingest(client, text, key)
        grant_support(settings, key)

    original = graph_context.snapshot

    def revoke_first_edge(*args, **kwargs):
        view = original(*args, **kwargs)
        first = min(
            view.edges.values(), key=lambda edge: (edge["relation"], edge["id"])
        )
        ev = first["evidence_ids"][0].removeprefix("ev_")
        with connect(settings) as conn:
            conn.execute(
                """
                DELETE FROM document_grants g USING evidence_chunks c, source_versions v
                WHERE c.id = %s::uuid AND v.id = c.version_id AND v.document_id = g.document_id
                  AND g.principal_id = 'support'
                """,
                (ev,),
            )
        return view

    monkeypatch.setattr(graph_context, "snapshot", revoke_first_edge)
    monkeypatch.setattr(graph_context, "MAX_EXPANDED_EDGES", 1)
    graph_votes = []

    def capture_graph_votes(*args, **kwargs):
        result = graph_context.graph_ids(*args, **kwargs)
        graph_votes.extend(result)
        return result

    monkeypatch.setattr(evidence, "graph_ids", capture_graph_votes)
    assert len(search(client, "Alpha", SUPPORT)) == 1
    assert graph_votes == []


def passages(settings, principal, query):
    from p04.evidence import resolve

    ids = graph_context.graph_ids(settings, principal, query, [], 40)
    return [passage.quote for passage in resolve(settings, principal, ids)]


def test_graph_context_is_two_hops_and_permission_scoped(vector_service):
    settings, client, _ = vector_service
    first = "Production Alpha depends on Production Beta."
    second = "Production Beta depends on Production Gamma."
    third = "Production Gamma depends on Production Delta."
    for key, text in (("first", first), ("second", second), ("third", third)):
        ingest(client, text, key)
    assert set(passages(settings, ENGINEER, "Alpha")) == {first, second}
    assert passages(settings, SUPPORTER, "Alpha") == []
    grant_support(settings, "first")
    assert passages(settings, SUPPORTER, "Alpha") == [first]
    grant_support(settings, "second")
    assert set(passages(settings, SUPPORTER, "Alpha")) == {first, second}
    assert passages(settings, ENGINEER, "Unrelated Quasar") == []


def test_graph_channel_adds_exact_context_to_api_results(vector_service, monkeypatch):
    settings, client, fake = vector_service
    first = "Production Alpha depends on Production Beta."
    second = "Production Beta depends on Production Gamma."
    ingest(client, first, "first")
    ingest(client, second, "second")
    assert backfill.index_batch(settings)[0] == 2

    # Force no semantic matches: the context must come from the graph channel.
    monkeypatch.setattr(
        fake, "encode", lambda texts, batch: [[0.0, 1.0] + [0.0] * 382 for _ in texts]
    )
    hits = search(client, "Alpha")
    assert {hit["quote"] for hit in hits} == {first, second}
    for hit in hits:
        assert (
            client.get(
                f"/v1/evidence/{hit['id']}",
                headers={"Authorization": "Bearer p03-synthetic-engineering"},
            ).json()
            == hit
        )
    monkeypatch.setenv("AIGNITE_SEMANTIC_ENABLED", "false")
    assert [hit["quote"] for hit in search(client, "Alpha")] == [first]


def test_graph_scope_does_not_cross_shared_team_nodes(vector_service):
    settings, client, _ = vector_service
    production = "Operations Team maintains Production Alpha."
    staging = "Operations Team maintains Staging Beta."
    ingest(client, production, "production")
    ingest(client, staging, "staging")
    assert passages(settings, ENGINEER, "Alpha") == [production]


def test_hidden_aliases_and_rejected_or_expired_edges_cannot_expand(vector_service):
    settings, client, _ = vector_service
    ingest(client, "Production Alpha depends on Production Beta.", "production")
    ingest(client, "Sandbox Alpha depends on Sandbox Beta.", "sandbox")
    ingest(
        client,
        "Support notes use the alias Common for both Production Alpha and Sandbox Alpha; the environment distinguishes them.",
        "alias",
    )
    grant_support(settings, "production")
    grant_support(settings, "sandbox")
    assert passages(settings, SUPPORTER, "Common") == []
    grant_support(settings, "alias")
    assert passages(settings, SUPPORTER, "production Common") == [
        "Production Alpha depends on Production Beta."
    ]
    with connect(settings) as conn:
        conn.execute(
            "UPDATE graph_assertions SET review_status = 'rejected' WHERE environment = 'production'"
        )
        conn.execute(
            "UPDATE graph_assertions SET effective_to = clock_timestamp() - interval '1 day' WHERE environment = 'sandbox'"
        )
    assert passages(settings, SUPPORTER, "Common") == []


def test_revoked_edges_cannot_supply_traversal_hops(vector_service, monkeypatch):
    settings, client, _ = vector_service
    ingest(client, "Production Alpha depends on Production Beta.", "first")
    ingest(client, "Production Beta depends on Production Gamma.", "second")
    grant_support(settings, "first")
    grant_support(settings, "second")
    original = graph_context.snapshot

    def revoke(*args, **kwargs):
        view = original(*args, **kwargs)
        with connect(settings) as conn:
            conn.execute("DELETE FROM document_grants WHERE principal_id = 'support'")
        return view

    monkeypatch.setattr(graph_context, "snapshot", revoke)
    assert passages(settings, SUPPORTER, "Alpha") == []


def test_cycles_limits_and_graph_failure_preserve_search(vector_service, monkeypatch):
    settings, client, _ = vector_service
    for key, text in (
        ("ab", "Production Alpha depends on Production Beta."),
        ("bc", "Production Beta depends on Production Gamma."),
        ("ca", "Production Gamma depends on Production Alpha."),
    ):
        ingest(client, text, key)
    assert len(passages(settings, ENGINEER, "Alpha")) == 3
    monkeypatch.setattr(graph_context, "MAX_EXPANDED_EDGES", 1)
    assert len(passages(settings, ENGINEER, "Alpha")) == 1
    assert backfill.index_batch(settings)[0] == 3

    def unavailable(*args, **kwargs):
        raise psycopg.OperationalError("Synthetic graph outage")

    monkeypatch.setattr(evidence, "graph_ids", unavailable)
    assert search(client, "Alpha")


def test_graph_votes_reuse_containing_search_chunks(vector_service):
    settings, client, _ = vector_service
    text = "Synthetic context for the dependency.\nProduction Alpha depends on Production Beta."
    ingest(client, text, "context")
    ids = graph_context.graph_ids(settings, ENGINEER, "Alpha", [], 40)
    with connect(settings) as conn:
        searchable = conn.execute(
            "SELECT id FROM evidence_chunks WHERE searchable"
        ).fetchone()["id"]
    assert ids == [searchable]
    assert passages(settings, ENGINEER, "Alpha") == [text]

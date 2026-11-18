import json

from test_graph import entities
from test_ingestion import ENGINEERING, SUPPORT, safe_error, validate
from test_p04_development import P02, seed_development_corpus
from test_retrieval import evidence, grant_support, ingest

from p03.db import connect

NOW = "2026-11-20T12:00:00Z"


def request(client, root, headers=ENGINEERING, **overrides):
    return client.post(
        "/v1/impact-analyses",
        headers=headers,
        json={
            "root_entity_id": root,
            "change": "Change the upstream service.",
            "environment": "production",
            "as_of": NOW,
            **overrides,
        },
    )


def checked(response):
    assert response.status_code == 200, response.text
    result = response.json()
    validate("ImpactAnalysis", result)
    return result


def test_development_impact_paths_match_fixture_and_preserve_scope(service):
    _, client = service
    manifest = seed_development_corpus(service)
    by_name = {
        value["name"]: value["id"] for value in entities(client, limit=100)["items"]
    }
    actual = {}
    for reference, entity in manifest["entities"].items():
        name, env = entity["name"], entity["environment"]
        if env and not name.casefold().startswith(env + " "):
            name = f"{env.title()} {name}"
        actual[reference] = by_name[name]

    cases = json.loads((P02 / "gold/development.json").read_bytes())["cases"]
    impact_cases = [case for case in cases if case["operation_id"] == "analyzeImpact"]
    assert len(impact_cases) == 5
    for case in impact_cases:
        params = {**case["request"]}
        root = actual[params.pop("root_entity_id")]
        result = checked(request(client, root, **params))
        expected = case["expected"]
        paths = {tuple(path["entity_ids"]) for path in result["paths"]}
        assert {entity for path in paths for entity in path[1:]} == {
            actual[item] for item in expected["reachable_entity_ids"]
        }, case["id"]
        assert {
            tuple(actual[item] for item in path) for path in expected["required_paths"]
        } <= paths, case["id"]
        assert result["limits"]["cutoff_reasons"] == expected["cutoff_reasons"]
        lengths = [len(path["edge_ids"]) for path in result["paths"]]
        assert lengths == sorted(lengths)
        edges = {edge["id"]: edge for edge in result["edges"]}
        for path in result["paths"]:
            for upstream, consumer, edge_id in zip(
                path["entity_ids"][:-1],
                path["entity_ids"][1:],
                path["edge_ids"],
                strict=True,
            ):
                edge = edges[edge_id]
                assert edge["relation"] == "depends_on"
                assert edge["review_status"] == "accepted"
                assert edge["scope"]["environment"] == params["environment"]
                assert (edge["from_entity_id"], edge["to_entity_id"]) == (
                    consumer,
                    upstream,
                )
        for item in [*result["edges"], *result["owners"]]:
            for citation in item["evidence_ids"]:
                response = evidence(client, citation)
                assert response.status_code == 200
                validate("Evidence", response.json())

    auth = actual["ent_prod_auth"]
    support = checked(request(client, auth, SUPPORT))
    assert [path["entity_ids"] for path in support["paths"]] == [
        [auth, actual["ent_prod_ordering"]]
    ]
    assert all(
        item["id"] != actual["ent_prod_invoicing"] for item in support["entities"]
    )
    assert [owner["owner_entity_id"] for owner in support["owners"]] == [
        actual["ent_checkout"]
    ]
    safe_error(request(client, auth, environment="sandbox"), 404, "not_found")


def test_impact_checks_bounds_review_and_current_grants(service):
    settings, client = service
    ingest(client, "Production Consumer depends on Production Root.", "assertion")
    ingest(
        client,
        "The proposed Production Preview widget would depend on Production Root if approved.",
        "proposed",
    )
    for key in ("assertion", "proposed"):
        grant_support(settings, key)
    [root] = entities(client, query="Production Root")["items"]

    with connect(settings) as conn:
        conn.execute(
            """UPDATE graph_assertions SET effective_from = '2026-11-20T12:00:00Z',
                                          effective_to = '2026-11-21T12:00:00Z'
               WHERE review_status = 'accepted'"""
        )
    assert (
        checked(request(client, root["id"], SUPPORT, as_of="2026-11-20T11:59:59Z"))[
            "paths"
        ]
        == []
    )
    assert (
        checked(request(client, root["id"], SUPPORT, as_of="2026-11-21T12:00:00Z"))[
            "paths"
        ]
        == []
    )
    result = checked(request(client, root["id"], SUPPORT))
    assert len(result["paths"]) == 1
    assert len(result["edges"]) == 1

    with connect(settings) as conn:
        conn.execute(
            """DELETE FROM document_grants USING documents
               WHERE documents.id = document_grants.document_id
               AND source_key = 'assertion' AND principal_id = 'support'"""
        )
    assert checked(request(client, root["id"], SUPPORT))["paths"] == []
    safe_error(
        request(client, root["id"], as_of="2026-11-20T12:00:00+00:00"),
        422,
        "unprocessable",
    )
    safe_error(
        request(client, root["id"], as_of="2026-02-31T12:00:00Z"), 422, "unprocessable"
    )


def test_impact_path_cap_counts_only_visible_expansion(service):
    _, client = service
    names = (
        "Alpha",
        "Beta",
        "Gamma",
        "Delta",
        "Epsilon",
        "Zeta",
        "Eta",
        "Theta",
        "Iota",
        "Kappa",
        "Lambda",
    )
    ingest(
        client,
        "\n".join(f"Production {name} depends on Production Root." for name in names),
        "many",
    )
    [root] = entities(client, query="Production Root")["items"]
    result = checked(request(client, root["id"]))
    assert len(result["paths"]) == 10
    assert result["limits"]["cutoff_reasons"] == ["path_limit"]

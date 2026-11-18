from uuid import UUID

from test_ingestion import ENGINEERING, SUPPORT, safe_error, validate
from test_p04_development import seed_development_corpus
from test_retrieval import evidence, grant_support, ingest

from p03.db import connect


def entities(client, headers=ENGINEERING, **params):
    response = client.get("/v1/entities", headers=headers, params=params)
    assert response.status_code == 200, response.text
    page = response.json()
    validate("EntityPage", page)
    return page


def graph(client, root, headers=ENGINEERING, depth=1):
    response = client.get(
        f"/v1/entities/{root}/graph", headers=headers, params={"depth": depth}
    )
    assert response.status_code == 200, response.text
    value = response.json()
    validate("Graph", value)
    return value


def test_graph_preserves_exact_visible_support_and_invalidates_individually(service):
    settings, client = service
    sentence = "Production Checkout depends on Production Identity for tokens."
    text = f"# Résumé 🧪\r\n\r\n{sentence}\r\n"
    ingest(client, text, "primary")
    ingest(client, text, "primary")
    ingest(client, sentence.replace("tokens", "sessions"), "backup")
    grant_support(settings, "primary")

    [root] = entities(client, query="identity")["items"]
    [edge] = graph(client, root["id"])["edges"]
    assert edge["to_entity_id"] == root["id"]
    assert edge["scope"]["environment"] == "production"
    assert len(edge["evidence_ids"]) == 2
    [visible] = graph(client, root["id"], SUPPORT)["edges"]
    assert visible["id"] == edge["id"]
    [citation_id] = visible["evidence_ids"]
    citation = evidence(client, citation_id, SUPPORT).json()
    validate("Evidence", citation)
    locator = citation["locator"]
    canonical = text.replace("\r\n", "\n")
    assert (
        canonical[locator["start_char"] : locator["end_char"]]
        == citation["quote"]
        == sentence
    )
    assert locator["start_line"] == locator["end_line"] == 3
    [private] = set(edge["evidence_ids"]) - {citation_id}
    safe_error(evidence(client, private, SUPPORT), 404, "not_found")

    with connect(settings) as conn:
        conn.execute(
            "UPDATE graph_assertions SET review_status = 'rejected' WHERE chunk_id = %s",
            (UUID(hex=citation_id.removeprefix("ev_")),),
        )
    [remaining] = graph(client, root["id"])["edges"]
    assert remaining["id"] == edge["id"]
    assert remaining["evidence_ids"] == [private]
    safe_error(
        client.get(f"/v1/entities/{root['id']}/graph", headers=SUPPORT),
        404,
        "not_found",
    )

    ingest(client, "Production Checkout has moved to a different workflow.", "backup")
    safe_error(evidence(client, private), 404, "not_found")
    assert entities(client, query="identity")["items"] == []


def test_cycles_scoped_aliases_and_cursors(service):
    settings, client = service
    for key, sentence in {
        "alpha": "Production Alpha depends on Production Beta for tokens.",
        "beta": "Production Beta depends on Production Gamma for tokens.",
        "gamma": "Production Gamma depends on Production Alpha for tokens.",
        "sandbox": "Sandbox Alpha depends on Sandbox Beta for tokens.",
        "aliases": "Support notes use the alias Common for both Production Alpha and Sandbox Alpha; the environment distinguishes them.",
        "ambiguous": (
            "Common depends on Production Beta for tokens. "
            "Production Delta depends on Sandbox Beta for tokens. "
            "In sandbox, the Production Delta service requests a token from the Production Beta."
        ),
    }.items():
        ingest(client, sentence, key)
    for key in ("alpha", "sandbox"):
        grant_support(settings, key)

    [prod, sandbox] = entities(client, query="Common")["items"]
    assert {prod["environment"], sandbox["environment"]} == {"production", "sandbox"}
    assert entities(client, SUPPORT, query="Common")["items"] == []
    assert entities(client, query="Delta")["items"] == []
    route = graph(client, prod["id"], depth=2)
    assert len(route["edges"]) == len(route["entities"]) == 3
    assert all(e["scope"]["environment"] == "production" for e in route["edges"])
    assert route["limits"]["cutoff_reasons"] == []
    assert graph(client, prod["id"], depth=0)["limits"]["cutoff_reasons"] == ["depth"]
    assert len(graph(client, prod["id"], SUPPORT, depth=2)["edges"]) == 1
    grant_support(settings, "aliases")
    assert len(entities(client, SUPPORT, query="Common")["items"]) == 2

    first = entities(client, SUPPORT, limit=1)
    cursor = first["next_cursor"]
    assert entities(client, SUPPORT, limit=1, cursor=cursor)["items"] != first["items"]
    safe_error(
        client.get(
            "/v1/entities", headers=ENGINEERING, params={"limit": 1, "cursor": cursor}
        ),
        422,
        "unprocessable",
    )
    with connect(settings) as conn:
        conn.execute(
            """DELETE FROM document_grants USING documents
               WHERE documents.id = document_grants.document_id
               AND documents.source_key = 'aliases' AND principal_id = 'support'"""
        )
    safe_error(
        client.get(
            "/v1/entities", headers=SUPPORT, params={"limit": 1, "cursor": cursor}
        ),
        422,
        "unprocessable",
    )
    assert entities(client, SUPPORT, query="Common")["items"] == []


def test_development_graph_has_each_current_reference_edge_and_exact_passage(service):
    _, client = service
    manifest = seed_development_corpus(service)
    current_versions = {
        row["version_id"]: row["content_sha256"]
        for row in manifest["records"]
        if row["status"] == "active"
    }
    actual = {
        (item["name"], item["environment"]): item["id"]
        for item in entities(client, limit=100)["items"]
    }

    def actual_id(gold_id):
        item = manifest["entities"][gold_id]
        name, environment = item["name"], item["environment"]
        if environment and not name.lower().startswith(environment + " "):
            name = f"{environment.title()} {name}"
        return actual[(name, environment)]

    for key, reference in manifest["edges"].items():
        source = actual_id(reference["from_entity_id"])
        if key == "edge_notices_receipts_rejected":
            target = actual_id(reference["to_entity_id"])
            assert all(
                (item["from_entity_id"], item["to_entity_id"]) != (source, target)
                for item in graph(client, source)["edges"]
            )
            continue

        quotes = [(manifest["evidence"][item]) for item in reference["evidence_ids"]]
        if any(item["version_id"] not in current_versions for item in quotes):
            assert all(
                (item["from_entity_id"], item["to_entity_id"])
                != (source, actual_id(reference["to_entity_id"]))
                for item in graph(client, source)["edges"]
            )
            continue

        [edge] = [
            item
            for item in graph(client, source)["edges"]
            if (item["from_entity_id"], item["relation"], item["to_entity_id"])
            == (source, reference["relation"], actual_id(reference["to_entity_id"]))
        ]
        assert edge["scope"] == reference["scope"], key
        assert edge["review_status"] == reference["review_status"], key
        citations = [evidence(client, item).json() for item in edge["evidence_ids"]]
        for citation in citations:
            validate("Evidence", citation)
        assert {
            (current_versions[item["version_id"]], item["quote"]) for item in quotes
        } <= {
            (item["source"]["content_sha256"], item["quote"]) for item in citations
        }, key

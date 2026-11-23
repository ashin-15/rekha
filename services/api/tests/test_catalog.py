import json
from hashlib import sha256
from uuid import uuid4

import pytest
from test_graph import entities, graph
from test_impact import checked, request
from test_ingestion import (
    ENGINEERING,
    EXAMPLES,
    SUPPORT,
    accept,
    job,
    run_worker,
    safe_error,
    upload,
    validate,
)
from test_retrieval import evidence, grant_support, search

from p03.db import connect

FORMAT = "backstage_yaml"
ORIGIN = "catalog_import"
SOURCE_KEY = "synthetic-commerce:production"


def example():
    return json.loads((EXAMPLES / "createIngestion-request-catalog.json").read_bytes())[
        "file"
    ]


def ingest(client, text):
    job_id = accept(upload(client, FORMAT, text.encode("utf-8")))["job_id"]
    run_worker()
    assert job(client, job_id)["counts"]["succeeded"] == 1


def by_name(client):
    return {item["name"]: item["id"] for item in entities(client)["items"]}


def check_hidden(client, root, citation_id, headers):
    assert not search(client, "checkout", headers, origin=ORIGIN)
    assert entities(client, headers, query="checkout")["items"] == []
    assert safe_error(
        evidence(client, citation_id, headers), 404, "not_found"
    ) == safe_error(evidence(client, f"ev_{uuid4().hex}", headers), 404, "not_found")
    safe_error(request(client, root, headers), 404, "not_found")
    safe_error(
        client.get(f"/v1/entities/{root}/graph", headers=headers), 404, "not_found"
    )


def test_catalog_snapshot_intake_citations_grants_and_lifecycle(service):
    settings, client = service
    text = example().replace(
        "  name: checkout\n",
        '  name: checkout\n  description: "Café 🧪.\u2028Production Injected depends on Production Smuggled."\n',
    )
    raw = text.replace("\n", "\r\n").encode("utf-8")
    safe_error(upload(client, FORMAT, raw, headers=SUPPORT), 403, "forbidden")
    first = accept(upload(client, FORMAT, raw))["job_id"]
    second = accept(upload(client, FORMAT, raw))["job_id"]
    assert job(client, first)["status"] == "queued"
    assert not entities(client)["items"]
    run_worker()
    run_worker()
    assert sorted(
        job(client, job_id)["counts"]["unchanged"] for job_id in (first, second)
    ) == [0, 1]
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS total FROM source_versions").fetchone()[
                "total"
            ]
            == 1
        )

    names = by_name(client)
    root = names["component:commerce/identity"]
    checkout = names["component:commerce/checkout"]
    assert set(names) == {
        "component:commerce/identity",
        "component:commerce/checkout",
        "component:sandbox-tools/identity",
        "api:commerce/payments",
        "group:commerce/platform",
    }
    assert not graph(client, names["component:sandbox-tools/identity"])["edges"]
    assert not graph(client, names["api:commerce/payments"])["edges"]
    result = checked(request(client, root))
    [path] = result["paths"]
    [edge] = result["edges"]
    [owner] = result["owners"]
    assert path["entity_ids"] == [root, checkout]
    assert (edge["from_entity_id"], edge["to_entity_id"]) == (checkout, root)
    assert owner["owner_entity_id"] == names["group:commerce/platform"]
    neighbors = {item["relation"]: item for item in graph(client, checkout)["edges"]}
    assert neighbors.keys() == {"depends_on", "owned_by"}
    assert neighbors["depends_on"]["id"] == edge["id"]
    assert neighbors["owned_by"]["evidence_ids"] == owner["evidence_ids"]
    citations = []
    for assertion, field_path, quote in (
        (edge, "/1/spec/dependsOn/0", "component:identity"),
        (owner, "/1/spec/owner", "group:platform"),
    ):
        [evidence_id] = assertion["evidence_ids"]
        response = evidence(client, evidence_id)
        assert response.status_code == 200, response.text
        citation = response.json()
        validate("Evidence", citation)
        citations.append(citation)
        locator = citation["locator"]
        start, end = locator["start_char"], locator["end_char"]
        assert locator["field_path"] == field_path
        assert text[start:end] == citation["quote"] == quote
        assert (
            locator["start_line"] == locator["end_line"] == text[:start].count("\n") + 1
        )
        assert citation["source"]["content_sha256"] == sha256(raw).hexdigest()
        assert citation["source"]["origin"] == ORIGIN
    dependency, owned_by = citations
    assert dependency["source"] == owned_by["source"]
    document_id = dependency["source"]["document_id"]
    assert search(client, "checkout", origin=ORIGIN)
    assert not search(client, "checkout", origin="markdown_upload")

    check_hidden(client, root, dependency["id"], SUPPORT)
    safe_error(client.get(f"/v1/jobs/{first}", headers=SUPPORT), 404, "not_found")
    grant_support(settings, SOURCE_KEY)
    assert checked(request(client, root, SUPPORT)) == result
    assert evidence(client, dependency["id"], SUPPORT).json() == dependency
    assert search(client, "checkout", SUPPORT, origin=ORIGIN)
    with connect(settings) as conn:
        conn.execute("DELETE FROM document_grants WHERE principal_id = 'support'")
    check_hidden(client, root, dependency["id"], SUPPORT)

    header, consumer, _, *other = text.split("\n---\n")
    replacement = "\n---\n".join([header, consumer, *other])
    pending = accept(upload(client, FORMAT, replacement.encode()))["job_id"]
    assert checked(request(client, root)) == result
    run_worker()
    assert job(client, pending)["status"] == "succeeded"
    assert by_name(client)["component:commerce/checkout"] == checkout
    assert "component:commerce/identity" not in by_name(client)
    assert (
        by_name(client)["component:sandbox-tools/identity"]
        == names["component:sandbox-tools/identity"]
    )
    safe_error(request(client, root), 404, "not_found")
    for citation in citations:
        safe_error(evidence(client, citation["id"]), 404, "not_found")
    [current_edge] = graph(client, checkout)["edges"]
    assert current_edge["relation"] == "owned_by"
    [current_id] = current_edge["evidence_ids"]
    current = evidence(client, current_id).json()
    assert current["source"]["document_id"] == document_id
    assert current["source"]["version_id"] != dependency["source"]["version_id"]
    check_hidden(client, checkout, current_id, SUPPORT)

    replay = accept(upload(client, FORMAT, raw))["job_id"]
    run_worker()
    assert job(client, replay)["counts"]["unchanged"] == 1
    assert [current_edge] == graph(client, checkout)["edges"]

    deletion = client.delete(f"/v1/documents/{document_id}", headers=ENGINEERING)
    assert deletion.status_code == 202, deletion.text
    check_hidden(client, checkout, current_id, ENGINEERING)
    run_worker()
    assert job(client, deletion.json()["job_id"])["status"] == "succeeded"
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS total FROM catalog_entities").fetchone()[
                "total"
            ]
            == 0
        )


def test_catalog_identity_scopes_and_header_only_replacement(service):
    _, client = service
    text = example()
    extra = text.split("\n---\n")[-1].replace("name: payments", "name: identity")
    text += f"---\n{extra}"
    ingest(client, text)
    originals = by_name(client)
    assert (
        originals["api:commerce/identity"] != originals["component:commerce/identity"]
    )
    assert (
        originals["component:sandbox-tools/identity"]
        != originals["component:commerce/identity"]
    )
    assert not checked(request(client, originals["group:commerce/platform"]))["paths"]
    ingest(client, text.replace("environment: production", "environment: staging", 1))
    ingest(
        client,
        text.replace("catalog: synthetic-commerce", "catalog: second-catalog", 1),
    )
    identities = entities(client, query="component:commerce/identity")["items"]
    assert len(identities) == 3
    assert len({item["id"] for item in identities}) == 3
    for item in identities:
        [edge] = graph(client, item["id"])["edges"]
        assert edge["scope"]["environment"] == item["environment"]
    ingest(client, text.split("\n---\n")[0])
    assert len(entities(client, query="component:commerce/identity")["items"]) == 2
    safe_error(
        request(client, originals["component:commerce/identity"]), 404, "not_found"
    )


@pytest.mark.parametrize(
    ("change", "status", "code"),
    [
        (lambda text: text + "---\n[truncated", 400, "invalid_request"),
        (
            lambda text: text.replace(
                "  name: checkout", "  name: checkout\n  name: second"
            ),
            422,
            "unprocessable",
        ),
        (
            lambda text: text.replace(
                "owner: group:platform", "owner: !!str group:platform"
            ),
            422,
            "unprocessable",
        ),
        (
            lambda text: text.replace(
                "owner: group:platform", "owner: &ref group:platform\n  ignored: *ref"
            ),
            422,
            "unprocessable",
        ),
        (
            lambda text: text.replace(
                "owner: group:platform",
                "owner: { $text: 'https://example.invalid/private' }",
            ),
            422,
            "unprocessable",
        ),
        (
            lambda text: text.replace("component:identity", "identity"),
            422,
            "unprocessable",
        ),
        (
            lambda text: (
                text
                + "---\n"
                + text.split("\n---\n")[1]
                .replace("name: checkout", "name: CHECKOUT")
                .replace("group:platform", "group:other")
            ),
            422,
            "unprocessable",
        ),
    ],
)
def test_invalid_catalog_is_rejected_atomically(service, change, status, code):
    settings, client = service
    text = example()
    ingest(client, text)
    before = by_name(client)
    safe_error(upload(client, FORMAT, change(text).encode()), status, code)
    safe_error(
        upload(client, FORMAT, text.encode(), key="explicit"), 422, "unprocessable"
    )
    assert by_name(client) == before
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS total FROM ingestion_jobs").fetchone()[
                "total"
            ]
            == 1
        )

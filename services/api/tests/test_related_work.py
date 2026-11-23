import json
from hashlib import sha256
from uuid import uuid4

from test_catalog import by_name
from test_graph import graph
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
from test_retrieval import evidence, grant_support

from p03 import worker
from p03.db import connect, migrate


def fixture(name):
    return json.loads(
        (EXAMPLES / f"createIngestion-request-related-{name}.json").read_bytes()
    )


def ingest(client, example, expected="succeeded"):
    job_id = accept(
        upload(
            client,
            example["format"],
            example["file"].encode(),
            example.get("source_key"),
        )
    )["job_id"]
    run_worker()
    assert job(client, job_id)["counts"][expected] == 1


def list_work(client, entity_id, headers=ENGINEERING, **params):
    return client.get(
        f"/v1/entities/{entity_id}/related-work", headers=headers, params=params
    )


def page(client, entity_id, headers=ENGINEERING, **params):
    response = list_work(client, entity_id, headers, **params)
    assert response.status_code == 200, response.text
    data = response.json()
    validate("RelatedWorkPage", data)
    assert data["entity_id"] == entity_id
    return data


def test_related_work_exact_sources_visibility_pagination_and_lifecycle(service):
    settings, client = service
    catalog = fixture("catalog")
    ticket = fixture("ticket")
    decision = fixture("decision")
    ticket_payload = json.loads(ticket["file"])
    record = ticket_payload["records"][0]
    ticket_line, other_line, *body = record["text"].split("\n")
    record["text"] = "\r\n".join(
        [
            f"Related-Ticket: ent_{uuid4().hex}",
            ticket_line,
            ticket_line,
            other_line,
            *body,
            "Related-Ticket: body_only",
        ]
    )
    ticket["file"] = json.dumps(ticket_payload, ensure_ascii=False)
    catalog["file"] = catalog["file"].replace(
        "    - api:commerce/unregistered",
        "    - api:commerce/unregistered\n    - commerce/payments\n"
        "    - {invalid: reference}\n    - component:identity",
    )
    for example in (ticket, decision, catalog):
        ingest(client, example)
    ingest(client, catalog, "unchanged")

    names = by_name(client)
    checkout = names["component:commerce/checkout"]
    identity = names["component:commerce/identity"]
    payments = names["api:commerce/payments"]
    refunds = names["api:commerce/refunds"]
    decoy = names["component:sandbox-tools/identity"]
    items = page(client, checkout)["items"]
    assert [row["type"] for row in items] == [
        "consumes_api",
        "decision_context",
        "provides_api",
        "ticket_context",
    ]
    consumes, decides, provides, tracks = items
    assert page(client, payments)["items"] == [consumes]
    assert page(client, refunds)["items"] == [provides]
    [identity_ticket] = page(client, identity)["items"]
    assert identity_ticket["type"] == tracks["type"]
    assert identity_ticket["document_id"] == tracks["document_id"]
    assert (
        evidence(client, identity_ticket["evidence_id"]).json()["quote"] == other_line
    )
    assert page(client, decoy)["items"] == []
    for context, sample, canonical, quote, field_path in (
        (
            consumes,
            catalog,
            catalog["file"],
            "commerce/payments",
            "/1/spec/consumesApis/0",
        ),
        (provides, catalog, catalog["file"], "'api:refunds'", "/1/spec/providesApis/0"),
        (decides, decision, decision["file"], f"Related-Decision: {checkout}", None),
        (tracks, ticket, record["text"].replace("\r\n", "\n"), ticket_line, None),
    ):
        response = evidence(client, context["evidence_id"])
        assert response.status_code == 200
        citation = response.json()
        validate("Evidence", citation)
        locator = citation["locator"]
        start, end = locator["start_char"], locator["end_char"]
        assert locator.get("field_path") == field_path
        assert start == canonical.index(quote)
        assert citation["quote"] == canonical[start:end] == quote
        assert (
            locator["start_line"]
            == locator["end_line"]
            == canonical[:start].count("\n") + 1
        )
        if field_path is None:
            assert (context["document_id"], context["title"]) == (
                citation["source"]["document_id"],
                citation["source"]["title"],
            )
        assert (
            citation["source"]["content_sha256"]
            == sha256(
                (
                    json.dumps(
                        record,
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    )
                    if sample is ticket
                    else sample["file"]
                ).encode()
            ).hexdigest()
        )

    assert {edge["relation"] for edge in graph(client, checkout)["edges"]} == {
        "depends_on",
        "owned_by",
    }
    assert checked(request(client, identity))["paths"][0]["entity_ids"] == [
        identity,
        checkout,
    ]
    for root in (payments, refunds, decoy, names["group:commerce/platform"], checkout):
        assert checked(request(client, root))["paths"] == []

    first = page(client, checkout, limit=2)
    assert first["items"] == items[:2]
    cursor = first["next_cursor"]
    assert page(client, checkout, limit=2, cursor=cursor) == {
        "entity_id": checkout,
        "items": items[2:],
        "next_cursor": None,
    }
    safe_error(
        list_work(client, checkout, cursor=cursor + "x", limit=2), 422, "unprocessable"
    )
    grant_support(settings, record["source_key"])
    hidden = safe_error(list_work(client, checkout, SUPPORT), 404, "not_found")
    assert hidden == safe_error(
        list_work(client, f"ent_{uuid4().hex}", SUPPORT), 404, "not_found"
    )
    grant_support(settings, "synthetic-r5:production")
    assert page(client, checkout, SUPPORT)["items"] == [consumes, provides, tracks]
    safe_error(
        list_work(client, checkout, SUPPORT, limit=2, cursor=cursor),
        422,
        "unprocessable",
    )
    support_cursor = page(client, checkout, SUPPORT, limit=2)["next_cursor"]
    with connect(settings) as conn:
        conn.execute(
            "DELETE FROM document_grants WHERE document_id = %s AND principal_id = 'support'",
            (tracks["document_id"],),
        )
    assert page(client, checkout, SUPPORT)["items"] == [consumes, provides]
    safe_error(
        list_work(client, checkout, SUPPORT, limit=2, cursor=support_cursor),
        422,
        "unprocessable",
    )
    safe_error(evidence(client, tracks["evidence_id"], SUPPORT), 404, "not_found")

    ingest(client, {**decision, "file": "# Replacement decision\n"})
    safe_error(
        list_work(client, checkout, cursor=cursor, limit=2), 422, "unprocessable"
    )
    safe_error(evidence(client, decides["evidence_id"]), 404, "not_found")
    assert page(client, checkout)["items"] == [consumes, provides, tracks]

    catalog_document = evidence(client, consumes["evidence_id"]).json()["source"][
        "document_id"
    ]
    updated = catalog["file"].replace("    - 'api:refunds'", "    - missing")
    ingest(client, {**catalog, "file": updated})
    safe_error(evidence(client, provides["evidence_id"]), 404, "not_found")
    assert [item["type"] for item in page(client, checkout)["items"]] == [
        "consumes_api",
        "ticket_context",
    ]
    assert page(client, refunds)["items"] == []
    response = client.delete(f"/v1/documents/{catalog_document}", headers=ENGINEERING)
    assert response.status_code == 202
    safe_error(list_work(client, checkout), 404, "not_found")
    run_worker()
    assert job(client, response.json()["job_id"])["status"] == "succeeded"


def test_migration_backfills_active_sources_without_changing_graph(
    service, monkeypatch
):
    settings, client = service
    with connect(settings) as conn:
        conn.execute("DROP TABLE related_work")
        conn.execute("DELETE FROM schema_migrations WHERE version = '008_related_work'")
    with monkeypatch.context() as legacy:
        legacy.setattr(worker, "index_related", lambda *_args: None)
        for name in ("catalog", "ticket", "decision"):
            sample = fixture(name)
            queued = accept(
                upload(
                    client,
                    sample["format"],
                    sample["file"].encode(),
                    sample.get("source_key"),
                )
            )
            lease = worker.claim(settings)
            assert lease is not None
            worker.process(settings, lease)
            assert job(client, queued["job_id"])["counts"]["succeeded"] == 1
    root = by_name(client)["component:commerce/checkout"]
    before_graph = graph(client, root)
    migrate(settings)
    after = page(client, root)
    assert len(after["items"]) == 4
    assert all(
        evidence(client, item["evidence_id"]).status_code == 200
        for item in after["items"]
    )
    migrate(settings)
    assert page(client, root) == after
    assert graph(client, root) == before_graph

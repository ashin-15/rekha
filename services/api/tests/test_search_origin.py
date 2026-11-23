import json

from test_ingestion import ENGINEERING, SUPPORT, accept, run_worker, safe_error, upload
from test_retrieval import evidence, grant_support, ingest, search

from p03.config import Principal
from p03.db import connect
from p04 import backfill
from p04.evidence import ranked_ids, semantic_ids


def import_records(client, records):
    export = json.dumps({"version": "1", "records": records})
    accept(upload(client, "export_json", export.encode()))
    run_worker()


def test_origin_filter_and_exact_evidence_for_every_source_kind(service):
    _, client = service
    ingest(client, "Zephyr specification in Markdown.", "spec")
    ingest(client, "Zephyr specification in plain text.", "notes", "text")
    import_records(
        client,
        [
            {
                "kind": kind,
                "source_key": "zephyr",
                "title": f"Zephyr {kind}",
                "text": f"Zephyr specification from a {kind}.",
            }
            for kind in ("ticket", "message")
        ],
    )

    unfiltered = search(client, "zephyr")
    expected = {hit["source"]["origin"]: hit for hit in unfiltered}
    assert len(unfiltered) == 4
    assert expected.keys() == {
        "markdown_upload",
        "text_upload",
        "ticket_import",
        "message_import",
    }
    for origin, original in expected.items():
        assert search(client, "zephyr", origin=origin) == [original]
        assert evidence(client, original["id"]).json() == original


def test_invalid_origin_returns_standard_validation_error(service):
    _, client = service

    for origin in (None, "", "MARKDOWN_UPLOAD", "file", ["text_upload"], {}, 1, True):
        response = client.post(
            "/v1/search",
            headers=ENGINEERING,
            json={"query": "zephyr", "origin": origin},
        )
        safe_error(response, 422, "unprocessable")


def test_origin_filters_before_lexical_pool_and_respects_support_grants(service):
    settings, client = service
    target = "The archived procedure covers zephyrs."
    ingest(client, target, "archive", "text")
    import_records(
        client,
        [
            {
                "kind": "ticket",
                "source_key": f"ticket-{i}",
                "title": f"Ticket {i}",
                "text": f"zephyr zephyr zephyr zephyr. Ticket {i}",
            }
            for i in range(45)
        ],
    )
    top = search(client, "zephyr", limit=20)
    assert len(top) == 20
    assert {hit["source"]["origin"] for hit in top} == {"ticket_import"}
    [match] = search(client, "zephyr", origin="text_upload")
    assert match["quote"] == target
    principal = Principal("engineering", can_ingest=True)
    unfiltered_pool = ranked_ids(settings, principal, "zephyr", 40)
    assert len(unfiltered_pool) == 40
    assert match["chunk_id"] not in {str(chunk) for chunk in unfiltered_pool}
    assert search(client, "zephyr", SUPPORT, origin="text_upload") == []
    grant_support(settings, "archive")
    assert search(client, "zephyr", SUPPORT, origin="text_upload") == [match]

    with connect(settings) as conn:
        conn.execute("DELETE FROM document_grants WHERE principal_id = 'support'")
    assert search(client, "zephyr", SUPPORT, origin="text_upload") == []
    safe_error(evidence(client, match["id"], SUPPORT), 404, "not_found")


def test_origin_tracks_the_active_upload_format(service):
    _, client = service
    ingest(client, "Zephyr old instructions.", "same-key")
    [old] = search(client, "zephyr", origin="markdown_upload")
    ingest(client, "Zephyr replacement instructions.", "same-key", "text")
    assert search(client, "zephyr", origin="markdown_upload") == []
    [current] = search(client, "zephyr", origin="text_upload")
    assert current["source"]["document_id"] == old["source"]["document_id"]
    assert current["source"]["version_id"] != old["source"]["version_id"]
    safe_error(evidence(client, old["id"]), 404, "not_found")


def test_origin_filters_before_vector_pool(vector_service, monkeypatch):
    settings, client, fake = vector_service

    def encode(texts, batch_size):
        return [
            ([1.0, 0.0] if "ship" in text else [0.8, 0.6]) + [0.0] * 382
            for text in texts
        ]

    monkeypatch.setattr(fake, "encode", encode)
    ingest(client, "A ship docked.", "dock")
    ingest(client, "The vessel arrived.", "arrival", "text")
    assert backfill.index_batch(settings)[0] == 2
    query = "ship"
    [match] = search(client, query, origin="text_upload")
    assert match["quote"] == "The vessel arrived."
    principal = Principal("engineering", can_ingest=True)
    assert str(semantic_ids(settings, principal, query, 1)[0]) != match["chunk_id"]
    [filtered] = semantic_ids(settings, principal, query, 1, origin_kind="text")
    assert str(filtered) == match["chunk_id"]
    assert search(client, query, SUPPORT, origin="text_upload") == []


def test_graph_origin_filter_excludes_other_origin_hops_and_aliases(
    vector_service, monkeypatch
):
    settings, client, fake = vector_service
    first = "Production Alpha depends on Production Zeta."
    bridge = "Production Alpha depends on Production Beta."
    second = "Production Beta depends on Production Gamma."
    alias = "Production Alpha is also known as Lighthouse."
    ingest(client, first, "first")
    ingest(client, bridge, "bridge", "text")
    ingest(client, second, "second")
    ingest(client, alias, "alias", "text")
    assert backfill.index_batch(settings)[0] == 4
    # Force no vector matches so only the graph can add the second-hop passage.
    monkeypatch.setattr(
        fake, "encode", lambda texts, batch: [[0.0, 1.0] + [0.0] * 382 for _ in texts]
    )

    assert second in {hit["quote"] for hit in search(client, "Alpha")}
    assert [
        hit["quote"] for hit in search(client, "Alpha", origin="markdown_upload")
    ] == [first]
    assert first in {hit["quote"] for hit in search(client, "Lighthouse")}
    assert search(client, "Lighthouse", origin="markdown_upload") == []

    grant_support(settings, "first")
    [hit] = search(client, "Alpha", SUPPORT, origin="markdown_upload")
    assert evidence(client, hit["id"], SUPPORT).json() == hit
    with connect(settings) as conn:
        conn.execute("DELETE FROM document_grants WHERE principal_id = 'support'")
    assert search(client, "Alpha", SUPPORT, origin="markdown_upload") == []

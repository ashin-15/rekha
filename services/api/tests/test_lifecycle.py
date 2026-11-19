from hashlib import sha256
from uuid import UUID, uuid4

from test_graph import entities
from test_ingestion import (
    ENGINEERING,
    SUPPORT,
    accept,
    run_worker,
    safe_error,
    upload,
    validate,
)
from test_retrieval import evidence, grant_support, ingest, search

from p03 import deletion
from p03.blobs import path_for
from p03.db import connect
from p03.worker import process


def test_tombstone_invalidates_every_evidence_surface_before_cleanup(service):
    settings, client = service
    sentence = (
        "The proposed Production Checkout service would depend on "
        "Production Identity if approved."
    )
    ingest(client, sentence, "lifecycle_graph")
    grant_support(settings, "lifecycle_graph")
    [citation] = search(client, "proposed Production Checkout dependency")
    document_id = UUID(citation["source"]["document_id"])
    evidence_id = citation["id"]
    [root] = entities(client, query="Production Identity")["items"]
    graph = client.get(f"/v1/entities/{root['id']}/graph", headers=ENGINEERING).json()
    assert graph["edges"]
    issues = client.get("/v1/issues", headers=ENGINEERING).json()["items"]
    [edge_issue] = [
        issue
        for issue in issues
        if issue["kind"] == "edge_review"
        and evidence_id in issue["edge"]["evidence_ids"]
    ]
    reviewed = client.post(
        f"/v1/issues/{edge_issue['id']}/reviews",
        headers=ENGINEERING,
        json={"decision": "accept", "reason": "Synthetic dependency confirmed."},
    )
    assert reviewed.status_code == 201, reviewed.text
    impact_payload = {
        "root_entity_id": root["id"],
        "change": "Verify the proposed dependency is active.",
        "environment": "production",
        "as_of": "2026-11-20T12:00:00Z",
    }
    before_delete = client.post(
        "/v1/impact-analyses", headers=ENGINEERING, json=impact_payload
    )
    assert before_delete.status_code == 200, before_delete.text
    assert before_delete.json()["paths"]

    denied = client.delete(f"/v1/documents/{document_id}", headers=SUPPORT)
    safe_error(denied, 403, "forbidden")
    invisible = client.delete(f"/v1/documents/{uuid4()}", headers=SUPPORT)
    missing = client.delete(f"/v1/documents/{uuid4()}", headers=ENGINEERING)
    assert safe_error(invisible, 404, "not_found") == safe_error(
        missing, 404, "not_found"
    )

    response = client.delete(f"/v1/documents/{document_id}", headers=ENGINEERING)
    assert response.status_code == 202, response.text
    accepted = response.json()
    validate("JobAccepted", accepted)
    job_id = accepted["job_id"]

    safe_error(evidence(client, evidence_id), 404, "not_found")
    assert search(client, "proposed Production Checkout dependency") == []
    assert entities(client, query="Production Identity")["items"] == []
    safe_error(
        client.get(f"/v1/entities/{root['id']}/graph", headers=ENGINEERING),
        404,
        "not_found",
    )
    safe_error(
        client.post("/v1/impact-analyses", headers=ENGINEERING, json=impact_payload),
        404,
        "not_found",
    )
    issue_response = client.get("/v1/issues", headers=ENGINEERING)
    assert issue_response.status_code == 200, issue_response.text
    assert evidence_id not in issue_response.text
    safe_error(
        client.post(
            f"/v1/issues/{edge_issue['id']}/reviews",
            headers=ENGINEERING,
            json={"decision": "accept", "reason": "No active source remains."},
        ),
        404,
        "not_found",
    )
    safe_error(client.get(f"/v1/jobs/{job_id}", headers=SUPPORT), 404, "not_found")
    queued = client.get(f"/v1/jobs/{job_id}", headers=ENGINEERING)
    assert queued.status_code == 200, queued.text
    validate("Job", queued.json())
    assert queued.json()["kind"] == "deletion"
    assert "document" not in queued.text.lower()
    assert "Production Checkout" not in queued.text
    with connect(settings) as conn:
        tombstone = conn.execute(
            "SELECT deleted_at, active_version_id FROM documents WHERE id = %s",
            (document_id,),
        ).fetchone()
        assert tombstone["deleted_at"] is not None
        assert tombstone["active_version_id"] is None

    run_worker()
    finished = client.get(f"/v1/jobs/{job_id}", headers=ENGINEERING)
    assert finished.status_code == 200, finished.text
    validate("Job", finished.json())
    assert finished.json()["status"] == "succeeded"
    with connect(settings) as conn:
        assert (
            conn.execute(
                "SELECT 1 FROM documents WHERE id = %s", (document_id,)
            ).fetchone()
            is None
        )
        assert (
            conn.execute(
                "SELECT 1 FROM evidence_chunks WHERE id = %s",
                (UUID(hex=evidence_id.removeprefix("ev_")),),
            ).fetchone()
            is None
        )
        audit = conn.execute(
            "SELECT reason, issue_snapshot FROM issue_reviews WHERE issue_id = %s",
            (edge_issue["id"],),
        ).fetchone()
        assert audit["reason"] == "Synthetic dependency confirmed."
        assert audit["issue_snapshot"] == {"redacted": True}
    remaining_issues = client.get("/v1/issues", headers=ENGINEERING).json()["items"]
    assert all(issue["id"] != edge_issue["id"] for issue in remaining_issues)
    safe_error(
        client.post(
            f"/v1/issues/{edge_issue['id']}/reviews",
            headers=ENGINEERING,
            json={"decision": "reject", "reason": "Source was removed."},
        ),
        404,
        "not_found",
    )

    assert safe_error(
        client.delete(f"/v1/documents/{document_id}", headers=ENGINEERING),
        404,
        "not_found",
    ) == safe_error(
        client.delete(f"/v1/documents/{uuid4()}", headers=ENGINEERING),
        404,
        "not_found",
    )


def test_cleanup_retries_after_worker_restart_and_keeps_shared_blobs(
    service, monkeypatch
):
    settings, client = service
    raw = b"Unique synthetic source text for lifecycle retry."
    first = accept(upload(client, "text", raw, "retry_a"))["job_id"]
    run_worker()
    digest = sha256(raw).hexdigest()
    owned_blob = path_for(settings.source_storage, digest)
    assert owned_blob.exists()

    with connect(settings) as conn:
        document_id = conn.execute(
            "SELECT id FROM documents WHERE source_key = 'retry_a'"
        ).fetchone()["id"]
    deletion_response = client.delete(
        f"/v1/documents/{document_id}", headers=ENGINEERING
    )
    assert deletion_response.status_code == 202, deletion_response.text
    job_id = UUID(deletion_response.json()["job_id"])

    lease = deletion.claim_deletion(settings)
    assert lease is not None and lease.kind == "deletion"
    original_delete = deletion.blobs.delete

    def fail_once(root, content_hash):
        raise OSError("synthetic cleanup interruption")

    monkeypatch.setattr(deletion.blobs, "delete", fail_once)
    process(settings, lease)
    assert owned_blob.exists()
    monkeypatch.setattr(deletion.blobs, "delete", original_delete)
    run_worker()

    result = client.get(f"/v1/jobs/{job_id}", headers=ENGINEERING)
    assert result.status_code == 200, result.text
    validate("Job", result.json())
    assert result.json()["status"] == "succeeded"
    assert not owned_blob.exists()
    assert client.get(f"/v1/jobs/{first}", headers=ENGINEERING).status_code == 404

    shared = b"Shared synthetic content remains while another document uses it."
    accept(upload(client, "text", shared, "shared_a"))
    run_worker()
    accept(upload(client, "text", shared, "shared_b"))
    run_worker()
    shared_blob = path_for(settings.source_storage, sha256(shared).hexdigest())
    with connect(settings) as conn:
        shared_id = conn.execute(
            "SELECT id FROM documents WHERE source_key = 'shared_a'"
        ).fetchone()["id"]
    removed_one = client.delete(f"/v1/documents/{shared_id}", headers=ENGINEERING)
    assert removed_one.status_code == 202
    run_worker()
    assert shared_blob.exists()
    with connect(settings) as conn:
        shared_id = conn.execute(
            "SELECT id FROM documents WHERE source_key = 'shared_b'"
        ).fetchone()["id"]
    removed_two = client.delete(f"/v1/documents/{shared_id}", headers=ENGINEERING)
    assert removed_two.status_code == 202
    run_worker()
    assert not shared_blob.exists()


def test_revoked_grant_and_replaced_source_are_resolved_at_read_time(service):
    settings, client = service
    ingest(client, "The synthetic Billing timeout is twelve seconds.", "revoked")
    grant_support(settings, "revoked")
    [old] = search(client, "Billing timeout", headers=SUPPORT)
    with connect(settings) as conn:
        conn.execute(
            "DELETE FROM document_grants WHERE principal_id = 'support' "
            "AND document_id IN (SELECT id FROM documents WHERE source_key = 'revoked')"
        )
    safe_error(evidence(client, old["id"], SUPPORT), 404, "not_found")
    assert search(client, "Billing timeout", headers=SUPPORT) == []

    ingest(client, "The synthetic Billing timeout is twenty seconds.", "revoked")
    [current] = search(client, "Billing timeout")
    assert current["source"]["version_id"] != old["source"]["version_id"]
    safe_error(evidence(client, old["id"]), 404, "not_found")

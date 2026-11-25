import hashlib
import hmac
import time
from uuid import uuid4

from test_ingestion import ENGINEERING, accept, run_worker, safe_error, upload
from test_retrieval import evidence, search

KEY = b"synthetic-workspace-signing-key-for-tests"


def authorization(account, *, seconds=60):
    namespace = hashlib.sha256(account.encode()).hexdigest()
    payload = f"workspace-v1.{namespace}.{int(time.time()) + seconds}"
    signature = hmac.digest(KEY, payload.encode(), "sha256").hex()
    return {"Authorization": f"Bearer {payload}.{signature}"}


def test_personal_workspaces_can_ingest_and_cannot_read_each_others_sources(
    service, monkeypatch
):
    _, client = service
    monkeypatch.setenv("AIGNITE_WORKSPACE_SIGNING_SECRET", KEY.decode())
    assert search(client, "orchard delivery", authorization("alice")) == []

    alice_job = accept(
        upload(
            client,
            "markdown",
            b"# Orchard policy\n\nThe orchard delivery window is fourteen days.",
            "policy",
            authorization("alice"),
        )
    )["job_id"]
    accept(
        upload(
            client,
            "markdown",
            b"# Harbor policy\n\nThe harbor delivery window is twenty days.",
            "policy",
            authorization("bob"),
        )
    )
    run_worker()
    run_worker()

    [alice_source] = search(client, "orchard delivery", authorization("alice"))
    [bob_source] = search(client, "harbor delivery", authorization("bob"))
    assert alice_source["source"]["document_id"] != bob_source["source"]["document_id"]
    bob_hits = search(client, "orchard delivery", authorization("bob"))
    assert all(
        hit["source"]["document_id"] == bob_source["source"]["document_id"]
        for hit in bob_hits
    )
    assert search(client, "orchard delivery", ENGINEERING) == []
    assert (
        evidence(client, alice_source["id"], authorization("alice")).status_code == 200
    )
    probe = evidence(client, alice_source["id"], authorization("bob"))
    assert safe_error(probe, 404, "not_found") == safe_error(
        evidence(client, f"ev_{uuid4().hex}", authorization("bob")), 404, "not_found"
    )
    job_path = f"/v1/jobs/{alice_job}"
    assert (
        client.get(job_path, headers=authorization("alice")).json()["status"]
        == "succeeded"
    )
    safe_error(client.get(job_path, headers=authorization("bob")), 404, "not_found")

    deletion_path = f"/v1/documents/{alice_source['source']['document_id']}"
    safe_error(
        client.delete(deletion_path, headers=authorization("bob")), 404, "not_found"
    )
    assert (
        client.delete(deletion_path, headers=authorization("alice")).status_code == 202
    )
    assert (
        search(client, "harbor delivery", authorization("bob"))[0]["id"]
        == bob_source["id"]
    )


def test_unsigned_expired_or_unconfigured_workspace_credentials_are_denied(
    service, monkeypatch
):
    _, client = service
    monkeypatch.delenv("AIGNITE_WORKSPACE_SIGNING_SECRET", raising=False)
    path = "/v1/entities"
    safe_error(client.get(path, headers=authorization("alice")), 401, "unauthenticated")

    monkeypatch.setenv("AIGNITE_WORKSPACE_SIGNING_SECRET", KEY.decode())
    alice = authorization("alice")
    bob = authorization("bob")
    alice["Authorization"] = alice["Authorization"].replace(
        alice["Authorization"].split(".")[1], bob["Authorization"].split(".")[1], 1
    )
    for headers in [
        alice,
        authorization("alice", seconds=-1),
        authorization("alice", seconds=120),
    ]:
        safe_error(client.get(path, headers=headers), 401, "unauthenticated")

    assert client.get(path, headers=authorization("alice")).status_code == 200
    assert client.get(path, headers=ENGINEERING).status_code == 200

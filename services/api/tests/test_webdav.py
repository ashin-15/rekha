import base64
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from types import SimpleNamespace
from uuid import uuid4
from xml.sax.saxutils import escape

import pytest
from cryptography.fernet import Fernet
from test_graph import entities, graph
from test_ingestion import ENGINEERING, SUPPORT, run_worker, safe_error, validate
from test_related_work import page
from test_retrieval import evidence, ingest, search

from p03.db import connect
from p03.webdav import Provider, source_key

FIRST = b"Production Aurora depends on Production Pulsar for bluequartz.\n"
SECOND = b"Production Aurora depends on Production Pulsar for redcalcite.\n"


@pytest.fixture
def dav(monkeypatch):
    provider = SimpleNamespace(files={}, inventory_extra="", requests=[])

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def reply(self, status, body=b"", **headers):
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            for key, value in headers.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def role(self):
            token = self.headers["Authorization"].removeprefix("Basic ")
            role, password = base64.b64decode(token).decode().split(":", 1)
            assert password == f"synthetic-{role}"
            provider.requests.append((self.command, self.path, role))
            return role

        def do_PROPFIND(self):
            assert self.role() == "inventory"
            assert self.path == "/dav/"
            assert self.headers["Depth"] == "1"
            assert b"resourcetype" in self.rfile.read(
                int(self.headers["Content-Length"])
            )
            entries = []
            for path in ["/dav/", *sorted(provider.files)]:
                kind = "<collection/>" if path == "/dav/" else ""
                entries.append(
                    f"<response><href>{escape(path)}</href><propstat><prop>"
                    f"<resourcetype>{kind}</resourcetype></prop>"
                    "<status>HTTP/1.1 200 OK</status></propstat></response>"
                )
            body = (
                '<multistatus xmlns="DAV:">'
                + "".join(entries)
                + provider.inventory_extra
                + "</multistatus>"
            )
            self.reply(207, body.encode())

        def do_GET(self):
            role = self.role()
            assert role in {"engineering", "support"}
            match self.files_for_path().get(role, 404):
                case bytes() as body:
                    self.reply(200, body)
                case 302:
                    self.reply(302, Location="/external")
                case status:
                    self.reply(status)

        def files_for_path(self):
            return provider.files.get(self.path, {})

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        provider.url = f"http://127.0.0.1:{server.server_port}/dav/"
        monkeypatch.setenv("AIGNITE_WEBDAV_URL", provider.url)
        for role in ("inventory", "engineering", "support"):
            monkeypatch.setenv(f"AIGNITE_WEBDAV_{role.upper()}_USER", role)
            monkeypatch.setenv(
                f"AIGNITE_WEBDAV_{role.upper()}_PASSWORD", f"synthetic-{role}"
            )
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield provider
        finally:
            server.shutdown()
            thread.join(timeout=5)


def run_poll(success=True):
    result = subprocess.run(
        [sys.executable, "-m", "p03.webdav"],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == (0 if success else 1), result.stderr
    return result.stderr


def test_webdav_replay_edit_grant_revocation_and_recreation(service, dav):
    settings, client = service
    path = "/dav/runbook.md"
    dav.files[path] = {"engineering": FIRST}
    ingest(
        client,
        "A local uploaded companion contains amberboulder.",
        source_key(dav.url + "runbook.md"),
    )
    assert "queued=1" in run_poll()
    assert "queued=0" in run_poll()
    assert search(client, "bluequartz") == []
    run_worker()

    [first] = search(client, "bluequartz")
    assert first["source"]["source_url"] == dav.url + "runbook.md"
    assert evidence(client, first["id"]).json() == first
    assert not search(client, "bluequartz", SUPPORT)
    [root] = entities(client, query="Pulsar")["items"]
    assert graph(client, root["id"])["edges"]

    dav.files[path] = {"engineering": FIRST, "support": FIRST}
    assert "queued=0, changed_grants=1" in run_poll()
    assert search(client, "bluequartz", SUPPORT) == [first]

    dav.files[path] = {"engineering": FIRST}
    assert "queued=0, changed_grants=1" in run_poll()
    safe_error(evidence(client, first["id"], SUPPORT), 404, "not_found")

    declaration = f"Related-Decision: {root['id']}"
    updated = declaration.encode() + b"\n\n" + SECOND
    dav.files[path] = {"engineering": updated, "support": updated}
    assert "queued=1" in run_poll()
    safe_error(evidence(client, first["id"], SUPPORT), 404, "not_found")
    assert not search(client, "bluequartz", SUPPORT)
    assert not entities(client, SUPPORT, query="Pulsar")["items"]
    run_worker()
    [second] = search(client, "redcalcite", SUPPORT)
    assert second["source"]["document_id"] == first["source"]["document_id"]
    assert second["source"]["version_id"] != first["source"]["version_id"]
    [related] = page(client, root["id"], SUPPORT)["items"]
    assert (
        evidence(client, related["evidence_id"], SUPPORT).json()["quote"] == declaration
    )

    dav.files[path] = {"engineering": FIRST, "support": 403}
    assert "queued=0, changed_grants=1" in run_poll()
    assert search(client, "bluequartz") == [first]
    safe_error(evidence(client, first["id"], SUPPORT), 404, "not_found")
    safe_error(evidence(client, related["evidence_id"], SUPPORT), 404, "not_found")
    safe_error(
        client.get(f"/v1/entities/{root['id']}/related-work", headers=SUPPORT),
        404,
        "not_found",
    )
    safe_error(
        client.get(f"/v1/entities/{root['id']}/graph", headers=SUPPORT),
        404,
        "not_found",
    )

    # A pending edit must not activate after the provider reverts to old content.
    dav.files[path] = {"engineering": b"Production Aurora uses tourmalines."}
    assert "queued=1" in run_poll()
    dav.files[path] = {"engineering": FIRST}
    assert "queued=0" in run_poll()
    run_worker()
    assert search(client, "bluequartz") == [first]
    assert not search(client, "tourmalines")
    del dav.files[path]
    assert "removed=1" in run_poll()
    safe_error(evidence(client, first["id"]), 404, "not_found")
    assert not entities(client, query="Pulsar")["items"]
    assert search(client, "amberboulder")

    dav.files[path] = {"engineering": FIRST}
    assert "queued=0" in run_poll()  # Existing tombstone.
    run_worker()  # Cleanup precedes ingestion.
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS total FROM source_versions").fetchone()[
                "total"
            ]
            == 1
        )  # Manual upload only.
    assert "queued=1" in run_poll()
    run_worker()
    run_worker()
    [recreated] = search(client, "bluequartz")
    assert recreated["source"]["document_id"] != first["source"]["document_id"]
    safe_error(evidence(client, first["id"]), 404, "not_found")


def test_webdav_uncertain_inventory_and_access_fail_closed(service, dav):
    settings, client = service
    path = "/dav/runbook.md"
    dav.files[path] = {"engineering": FIRST, "support": FIRST}
    run_poll()
    run_worker()
    [first] = search(client, "bluequartz")
    [root] = entities(client, query="Pulsar")["items"]
    safe_error(evidence(client, f"ev_{uuid4().hex}", SUPPORT), 404, "not_found")

    for roles in (
        {"engineering": FIRST, "support": 503},
        {"engineering": FIRST, "support": 401},
        {"engineering": FIRST, "support": 302},
        {"engineering": FIRST, "support": SECOND},
        {"engineering": b"\0", "support": b"\0"},
    ):
        dav.files[path] = roles
        assert "uncertain=1" in run_poll(success=False)
        assert not search(client, "bluequartz")
        safe_error(evidence(client, first["id"], SUPPORT), 404, "not_found")
        assert not entities(client, SUPPORT, query="Pulsar")["items"]
    assert all(path != "/external" for _, path, _ in dav.requests)

    for entry in (
        "<response><href>/dav/other.md</href><status>HTTP/1.1 503 Unavailable</status></response>",
        "<response><href>http://127.0.0.1:9/dav/other.md</href></response>",
        "<response><href>/dav/a%2fb.md</href></response>",
    ):
        dav.files[path] = {"engineering": FIRST, "support": FIRST}
        dav.inventory_extra = ""
        assert "queued=0" in run_poll()
        assert search(client, "bluequartz", SUPPORT) == [first]
        dav.inventory_extra = entry
        dav.files.clear()
        assert "inventory uncertain" in run_poll(success=False)
        safe_error(
            client.get(f"/v1/entities/{root['id']}/graph", headers=SUPPORT),
            404,
            "not_found",
        )
        assert not search(client, "bluequartz")
        with connect(settings) as conn:
            assert conn.execute("SELECT 1 FROM deletion_jobs").fetchone() is None

    assert Provider.from_env().collection == dav.url


def test_workspace_webdav_admin_keeps_credentials_private_and_serializes_runs(
    service, dav, monkeypatch
):
    settings, client = service
    monkeypatch.setenv("AIGNITE_WEBDAV_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("AIGNITE_WEBDAV_ALLOWED_ORIGINS", dav.url.removesuffix("/dav/"))
    dav.files["/dav/runbook.md"] = {"engineering": FIRST, "support": FIRST}
    path = "/v1/connectors/webdav"
    payload = {
        "collection": dav.url,
        "inventory": {"user": "inventory", "password": "synthetic-inventory"},
        "reader": {"user": "engineering", "password": "synthetic-engineering"},
        "support_reader": {"user": "support", "password": "synthetic-support"},
    }
    safe_error(client.get(path, headers=SUPPORT), 403, "forbidden")
    safe_error(client.post(path, headers=SUPPORT, json=payload), 403, "forbidden")
    safe_error(
        client.post(
            path,
            headers=ENGINEERING,
            json={**payload, "collection": "https://not-allowed.invalid/dav/"},
        ),
        422,
        "unprocessable",
    )
    saved = client.post(path, headers=ENGINEERING, json=payload)
    assert saved.status_code == 200, saved.text
    validate("WebDAVConnector", saved.json())
    assert "synthetic-" not in saved.text
    with connect(settings) as conn:
        [row] = conn.execute(
            "SELECT encrypted_credentials FROM webdav_connectors"
        ).fetchall()
        assert b"synthetic-" not in bytes(row["encrypted_credentials"])

    def queue(operation, headers=ENGINEERING):
        return client.post(
            f"{path}/runs", headers=headers, json={"operation": operation}
        )

    safe_error(queue("sync", SUPPORT), 403, "forbidden")
    tested = queue("test")
    assert tested.status_code == 202
    validate("WebDAVRun", tested.json())
    safe_error(queue("sync"), 409, "conflict")
    run_worker()
    history = client.get(path, headers=ENGINEERING).json()["runs"]
    assert history[0]["status"] == "succeeded"
    assert search(client, "bluequartz") == []

    assert queue("sync").status_code == 202
    run_worker()
    run_worker()
    [first] = search(client, "bluequartz", SUPPORT)
    assert first["source"]["source_url"] == dav.url + "runbook.md"
    dav.files["/dav/runbook.md"].pop("support")
    assert queue("sync").status_code == 202
    run_worker()
    safe_error(evidence(client, first["id"], SUPPORT), 404, "not_found")
    assert evidence(client, first["id"], ENGINEERING).status_code == 200

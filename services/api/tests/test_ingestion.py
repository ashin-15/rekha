import json
import os
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from threading import Thread
from uuid import UUID, uuid4

import httpx
import psycopg
import pytest
import uvicorn
import yaml
from jsonschema import Draft202012Validator, FormatChecker
from psycopg import sql
from psycopg.conninfo import make_conninfo

from main import app
from p03.blobs import path_for
from p03.config import Settings
from p03.db import connect, migrate
from p03.intake import MAX_UPLOAD_BYTES
from p03.worker import MAX_ATTEMPTS, Lease, claim, process

CONTRACT = Path(__file__).resolve().parents[3] / "packages" / "contracts"
EXAMPLES = CONTRACT / "examples" / "0.1.0"
ENGINEERING = {"Authorization": "Bearer p03-synthetic-engineering"}
SUPPORT = {"Authorization": "Bearer p03-synthetic-support"}


def validate(name, data):
    spec = yaml.safe_load((CONTRACT / "openapi.yaml").read_text(encoding="utf-8"))
    schema = {"$ref": f"#/components/schemas/{name}", "components": spec["components"]}
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(data)


@pytest.fixture
def service(tmp_path, monkeypatch):
    base_url = os.environ.get("AIGNITE_TEST_DATABASE_URL")
    if not base_url:
        pytest.skip("Set AIGNITE_TEST_DATABASE_URL to a disposable PostgreSQL database")
    schema_name = f"p03_{uuid4().hex}"
    schema = sql.Identifier(schema_name)
    with psycopg.connect(base_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        try:
            monkeypatch.setenv(
                "DATABASE_URL",
                make_conninfo(base_url, options=f"-csearch_path={schema_name}"),
            )
            monkeypatch.setenv("SOURCE_STORAGE_DIR", str(tmp_path / "uploads"))
            monkeypatch.setenv(
                "AIGNITE_ENGINEERING_CREDENTIAL",
                ENGINEERING["Authorization"].split()[1],
            )
            monkeypatch.setenv(
                "AIGNITE_SUPPORT_CREDENTIAL", SUPPORT["Authorization"].split()[1]
            )
            settings = Settings.from_env()
            migrate(settings)
            migrate(settings)

            with socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                server = uvicorn.Server(
                    uvicorn.Config(app, log_level="warning", lifespan="off")
                )
                thread = Thread(
                    target=server.run, kwargs={"sockets": [listener]}, daemon=True
                )
                thread.start()
                try:
                    deadline = time.monotonic() + 5
                    while (
                        not server.started
                        and thread.is_alive()
                        and time.monotonic() < deadline
                    ):
                        time.sleep(0.01)
                    assert server.started
                    with httpx.Client(
                        base_url=f"http://127.0.0.1:{listener.getsockname()[1]}"
                    ) as client:
                        yield settings, client
                finally:
                    server.should_exit = True
                    thread.join(timeout=5)
                    assert not thread.is_alive()
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))


def upload(client, format, raw, key=None, headers=ENGINEERING):
    fields = {"format": format}
    if key is not None:
        fields["source_key"] = key
    return client.post(
        "/v1/ingestions", data=fields, files={"file": ("source", raw)}, headers=headers
    )


def accept(response):
    assert response.status_code == 202, response.text
    result = response.json()
    validate("IngestionAccepted", result)
    return result


def job(client, job_id):
    response = client.get(f"/v1/jobs/{job_id}", headers=ENGINEERING)
    assert response.status_code == 200, response.text
    result = response.json()
    validate("Job", result)
    return result


def safe_error(response, status, code):
    assert response.status_code == status, response.text
    data = response.json()
    validate("Error", data)
    assert data["code"] == code
    assert data["details"] == []
    return {key: value for key, value in data.items() if key != "request_id"}


def run_worker():
    subprocess.run(
        [sys.executable, "-m", "p03.worker", "--once"], check=True, timeout=10
    )


def expire(settings, job_id):
    with connect(settings) as conn:
        conn.execute(
            "UPDATE ingestion_jobs SET lease_until = clock_timestamp() - interval '1 second' WHERE id = %s",
            (UUID(job_id),),
        )


def test_markdown_retry_preserves_raw_bytes_and_exact_version_spans(service):
    settings, client = service
    example = json.loads(
        (EXAMPLES / "createIngestion-request-markdown.json").read_bytes()
    )
    raw = (example["file"].replace("\n", "\r\n") + "Résumé 🧪\r\n").encode()
    first = accept(upload(client, "markdown", raw, example["source_key"]))["job_id"]
    assert job(client, first)["status"] == "queued"
    run_worker()
    assert job(client, first)["counts"] == {
        "total": 1,
        "unchanged": 0,
        "succeeded": 1,
        "failed": 0,
    }

    repeat = accept(upload(client, "markdown", raw, example["source_key"]))["job_id"]
    run_worker()
    assert job(client, repeat)["counts"]["unchanged"] == 1
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT v.*, d.active_version_id, c.start_char, c.end_char, c.start_line, c.end_line
            FROM documents d JOIN source_versions v ON v.document_id = d.id
            JOIN evidence_chunks c ON c.version_id = v.id
            """
        ).fetchall()
    [row] = rows
    digest = sha256(raw).hexdigest()
    assert row["content_hash"] == digest
    assert path_for(settings.source_storage, digest).read_bytes() == raw
    text = raw.decode().replace("\r\n", "\n")
    assert row["canonical_text"] == text
    assert row["id"] == row["active_version_id"]
    assert text[row["start_char"] : row["end_char"]] == text.strip()
    assert (row["start_line"], row["end_line"]) == (1, text.count("\n"))


def test_export_partial_failure_and_visible_job_projection(service):
    settings, client = service
    example = json.loads(
        (EXAMPLES / "createIngestion-request-export.json").read_bytes()
    )
    export = json.loads(example["file"])
    record = export["records"][0]
    export["records"] += [
        {**record, "kind": "message", "title": "Fixture résumé"},
        {**record, "kind": "pdf"},
        {**record, "text": ""},
    ]
    result = accept(upload(client, "export_json", json.dumps(export).encode()))
    job_id = result["job_id"]
    assert [row["code"] for row in result["rejected_sources"]] == [
        "duplicate_source_key",
        "unsupported_source",
        "invalid_source",
    ]
    safe_error(
        upload(client, "export_json", json.dumps(export).encode(), headers=SUPPORT),
        403,
        "forbidden",
    )

    run_worker()
    finished = job(client, job_id)
    assert finished["status"] == "partial_failure"
    assert finished["counts"] == {
        "total": 5,
        "unchanged": 0,
        "succeeded": 2,
        "failed": 3,
    }
    assert finished["errors"] == result["rejected_sources"]
    hidden = safe_error(
        client.get(f"/v1/jobs/{job_id}", headers=SUPPORT), 404, "not_found"
    )
    missing = safe_error(
        client.get(f"/v1/jobs/{uuid4()}", headers=SUPPORT), 404, "not_found"
    )
    assert hidden == missing

    with connect(settings) as conn:
        rows = conn.execute(
            "SELECT family, content_hash FROM documents d JOIN source_versions v ON v.document_id = d.id"
        ).fetchall()
        hashes = {row["family"]: row["content_hash"] for row in rows}
        for export_row in (record, export["records"][2]):
            raw = json.dumps(
                export_row, sort_keys=True, ensure_ascii=False, separators=(",", ":")
            ).encode()
            assert hashes[export_row["kind"]] == sha256(raw).hexdigest()
        conn.execute(
            "DELETE FROM document_grants WHERE document_id IN (SELECT id FROM documents WHERE family = 'message')"
        )

    projected = job(client, job_id)
    assert projected["counts"] == {
        "total": 4,
        "unchanged": 0,
        "succeeded": 1,
        "failed": 3,
    }
    with connect(settings) as conn:
        conn.execute("DELETE FROM document_grants")
    assert (
        safe_error(
            client.get(f"/v1/jobs/{job_id}", headers=ENGINEERING), 404, "not_found"
        )
        == missing
    )


def test_restart_reclaims_expired_lease_and_fences_stale_worker(service):
    settings, client = service
    job_id = accept(upload(client, "text", b"Durable restart example.", "restart"))[
        "job_id"
    ]
    claimed = subprocess.run(
        [
            sys.executable,
            "-c",
            "from p03.worker import claim, Settings; print(claim(Settings.from_env()).token)",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    stale = Lease(UUID(job_id), UUID(claimed.stdout.strip()))
    assert job(client, job_id)["status"] == "running"
    assert claim(settings) is None
    expire(settings, job_id)
    process(settings, stale)
    assert job(client, job_id)["counts"]["succeeded"] == 0

    run_worker()
    process(settings, stale)
    assert job(client, job_id)["counts"]["succeeded"] == 1
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS n FROM evidence_chunks").fetchone()["n"]
            == 1
        )
        assert (
            conn.execute("SELECT attempts FROM ingestion_jobs").fetchone()["attempts"]
            == 2
        )


def test_exhausted_lease_reports_safe_failure(service):
    settings, client = service
    job_id = accept(upload(client, "text", b"Attempt cap example.", "cap"))["job_id"]
    for _ in range(MAX_ATTEMPTS):
        assert claim(settings).job_id == UUID(job_id)
        expire(settings, job_id)
    run_worker()
    result = job(client, job_id)
    assert result["status"] == "failed"
    assert result["errors"] == [
        {
            "input_index": 0,
            "code": "indexing_failed",
            "message": "The source could not be indexed.",
        }
    ]


def test_failed_replacement_and_out_of_order_workers_keep_correct_version(service):
    settings, client = service

    def active_text():
        with connect(settings) as conn:
            row = conn.execute(
                "SELECT v.canonical_text FROM documents d JOIN source_versions v ON v.id = d.active_version_id"
            ).fetchone()
            return row["canonical_text"]

    accept(upload(client, "text", b"initial", "replacement"))
    run_worker()
    payload = b"failed replacement"
    failure = accept(upload(client, "text", payload, "replacement"))["job_id"]
    path_for(settings.source_storage, sha256(payload).hexdigest()).unlink()
    run_worker()
    assert job(client, failure)["errors"][0]["code"] == "indexing_failed"
    assert active_text() == "initial"

    accept(upload(client, "text", b"older update", "replacement"))
    older = claim(settings)
    accept(upload(client, "text", b"newer update", "replacement"))
    newer = claim(settings)
    process(settings, newer)
    process(settings, older)
    assert active_text() == "newer update"


def test_concurrent_duplicate_imports_share_one_version(service):
    settings, client = service
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = list(
            pool.map(
                lambda _: accept(upload(client, "text", b"same payload", "duplicate"))[
                    "job_id"
                ],
                range(2),
            )
        )
        leases = list(pool.map(lambda _: claim(settings), range(2)))
        list(pool.map(lambda lease: process(settings, lease), leases))
    outcomes = [job(client, job_id)["counts"] for job_id in jobs]
    assert sum(counts["unchanged"] for counts in outcomes) == 1
    assert sum(counts["succeeded"] for counts in outcomes) == 1
    with connect(settings) as conn:
        for table in ("documents", "source_versions", "evidence_chunks"):
            query = sql.SQL("SELECT count(*) AS n FROM {}").format(
                sql.Identifier(table)
            )
            assert conn.execute(query).fetchone()["n"] == 1


def test_rejects_bad_requests_and_enforces_size(service):
    settings, client = service
    response = upload(client, "text", b"example", "auth", headers={})
    safe_error(response, 401, "unauthenticated")
    assert response.headers["WWW-Authenticate"] == "Bearer"
    safe_error(upload(client, "pdf", b"%PDF-1.7", "pdf"), 415, "unsupported_format")
    safe_error(
        upload(client, "text", b"%PDF-1.7\xff", "pdf"), 415, "unsupported_format"
    )
    safe_error(upload(client, "text", b"\xff", "invalid"), 422, "unprocessable")
    safe_error(upload(client, "text", b"x"), 422, "unprocessable")
    safe_error(upload(client, "export_json", b"{missing json"), 400, "invalid_request")
    safe_error(
        upload(client, "export_json", b'{"version":"1","records":[{}]}'),
        422,
        "unprocessable",
    )
    safe_error(
        upload(client, "text", b"x" * (MAX_UPLOAD_BYTES + 1), "big"), 413, "too_large"
    )
    safe_error(
        upload(client, "text", b"x" * (MAX_UPLOAD_BYTES + 64 * 1024), "big"),
        413,
        "too_large",
    )
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS n FROM ingestion_jobs").fetchone()["n"]
            == 0
        )
    accept(upload(client, "text", b"x" * MAX_UPLOAD_BYTES, "limit"))

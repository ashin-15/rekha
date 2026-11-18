"""Seed a disposable P05 PostgreSQL workspace through the live ingestion API."""

import argparse
import json
import os
import time
from pathlib import Path

import httpx
import psycopg

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
FAMILY = {
    "markdown_upload": "file",
    "ticket_import": "ticket",
    "message_import": "message",
}


def submit_sources(api, records):
    uploaded = set()
    jobs = []
    for record in records:
        path = FIXTURES / record["path"]
        if path in uploaded:
            continue
        if record["origin"] == "markdown_upload":
            data = {"format": "markdown", "source_key": record["source_key"]}
        else:
            data = {"format": "export_json"}
        response = api.post(
            "/v1/ingestions", data=data, files={"file": (path.name, path.read_bytes())}
        )
        response.raise_for_status()
        body = response.json()
        if body["rejected_sources"]:
            raise RuntimeError(f"The API rejected rows from {path.name}")
        uploaded.add(path)
        jobs.append(body["job_id"])
    return jobs


def wait_for_ingestion(api, job_ids):
    deadline = time.monotonic() + 120
    while job_ids:
        pending = []
        for job_id in job_ids:
            response = api.get(f"/v1/jobs/{job_id}")
            response.raise_for_status()
            status = response.json()["status"]
            if status in {"queued", "running"}:
                pending.append(job_id)
            elif status != "succeeded":
                raise RuntimeError(f"Fixture ingestion job {job_id} ended as {status}")
        job_ids = pending
        if job_ids:
            if time.monotonic() >= deadline:
                raise TimeoutError("Timed out waiting for the fixture ingestion worker")
            time.sleep(0.5)


def seed_grants(conn, records):
    support_grants = 0
    for record in records:
        if (
            record["status"] != "active"
            or "persona_support" not in record["visible_to"]
        ):
            continue
        result = conn.execute(
            """
            INSERT INTO document_grants (document_id, principal_id)
            SELECT id, 'support' FROM documents
            WHERE workspace = 'demo' AND family = %s AND source_key = %s
            """,
            (FAMILY[record["origin"]], record["source_key"]),
        )
        if result.rowcount != 1:
            raise RuntimeError(
                f"Missing active fixture document for {record['source_key']}"
            )
        support_grants += 1
    return support_grants


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    manifest = json.loads((FIXTURES / "p02/manifest.json").read_text(encoding="utf-8"))
    records = manifest["records"]
    credential = os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"]
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        if conn.execute("SELECT EXISTS (SELECT 1 FROM documents)").fetchone()[0]:
            raise RuntimeError(
                "Use an empty, disposable database for P05 fixture seeding"
            )
        with httpx.Client(
            base_url=args.api_base, headers={"Authorization": f"Bearer {credential}"}
        ) as api:
            wait_for_ingestion(api, submit_sources(api, records))
        with conn.transaction():
            versions = conn.execute("SELECT count(*) FROM source_versions").fetchone()[
                0
            ]
            if versions != len(records):
                raise RuntimeError(
                    f"Expected {len(records)} source versions, found {versions}"
                )
            grants = seed_grants(conn, records)
    print(
        f"Seeded {versions} source versions and {grants} Support grants through the P05 setup."
    )


if __name__ == "__main__":
    main()

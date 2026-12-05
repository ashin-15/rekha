import json
from pathlib import Path

from test_ingestion import ENGINEERING, SUPPORT, accept, upload
from test_retrieval import ask, evidence

from p03.db import connect
from p03.worker import claim, process

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures"
P02 = FIXTURES / "p02"
FAMILIES = {
    "markdown_upload": "file",
    "ticket_import": "ticket",
    "message_import": "message",
}


def import_development_corpus(service, headers=ENGINEERING):
    settings, client = service
    manifest = json.loads((P02 / "manifest.json").read_bytes())
    records = sorted(manifest["records"], key=lambda row: row["status"] != "superseded")
    exports = set()
    for row in records:
        path = FIXTURES / row["path"]
        if row["origin"] == "markdown_upload":
            accept(
                upload(
                    client, "markdown", path.read_bytes(), row["source_key"], headers
                )
            )
        else:
            exports.add(path)
    for path in sorted(exports):
        assert not accept(
            upload(client, "export_json", path.read_bytes(), headers=headers)
        )["rejected_sources"]
    while lease := claim(settings):
        process(settings, lease)

    return manifest


def seed_development_corpus(service):
    settings, _ = service
    manifest = import_development_corpus(service)
    with connect(settings) as conn:
        for row in manifest["records"]:
            if row["status"] == "active" and "persona_support" in row["visible_to"]:
                conn.execute(
                    """
                    INSERT INTO document_grants (document_id, principal_id)
                    SELECT id, 'support' FROM documents WHERE family = %s AND source_key = %s
                    """,
                    (FAMILIES[row["origin"]], row["source_key"]),
                )

    return manifest


def test_development_questions_match_exact_passages_and_access_scope(service):
    _, client = service
    manifest = seed_development_corpus(service)
    smoke_ids = set(json.loads((P02 / "checks.json").read_bytes())["g1_smoke_case_ids"])
    regression_ids = {
        "P02-D07",
        "P02-D08",
        "P02-X02",
        "P02-X04",
        "P02-X05",
        "P02-A03",
        "P02-A04",
    }
    question_ids = smoke_ids | regression_ids
    cases = json.loads((P02 / "gold/development.json").read_bytes())["cases"]
    versions = {record["version_id"]: record for record in manifest["records"]}
    checked = set()
    for case in cases:
        if case["id"] not in question_ids:
            continue
        checked.add(case["id"])
        headers = SUPPORT if case["persona"] == "persona_support" else ENGINEERING
        answer = ask(client, case["request"]["question"], headers)
        expected = case["expected"]
        assert answer["status"] == expected["status"], case["id"]
        assert answer.get("reason") == expected.get("reason"), case["id"]

        cited = {item["id"]: item for item in answer.get("evidence", [])}
        for citation in cited.values():
            response = evidence(client, citation["id"], headers)
            assert response.status_code == 200 and response.json() == citation
        actual_spans = {
            (cited[key]["source"]["content_sha256"], " ".join(item["text"].split()))
            for item in answer.get("claims", [])
            for key in item["evidence_ids"]
        }
        expected_spans = set()
        for item in expected.get("claims", []):
            for key in item["evidence_ids"]:
                span = manifest["evidence"][key]
                expected_spans.add(
                    (
                        versions[span["version_id"]]["content_sha256"],
                        " ".join(span["quote"].split()),
                    )
                )
        assert actual_spans == expected_spans, case["id"]

        if case["id"] == "P02-X01":
            # Support can see the change and consumer, but lacks one dependency link.
            denied = ask(client, case["request"]["question"], SUPPORT)
            assert denied["status"] == "abstained"
            assert denied["reason"] == "insufficient_evidence"
    assert checked == question_ids

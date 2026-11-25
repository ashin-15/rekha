from test_ingestion import ENGINEERING, SUPPORT, accept, safe_error, upload, validate
from test_retrieval import ingest

from p03.db import connect


def test_summary_matches_visible_open_findings_and_masks_indexing_failures(service):
    settings, client = service
    ingest(
        client,
        "# Checklist\n\nReview this cutover checklist by January 1, 2020 at 10:00 UTC.",
        "summary-freshness",
    )
    failed_job = accept(
        upload(client, "markdown", b"# Indexing failure", "failed-summary-source")
    )["job_id"]
    with connect(settings) as conn:
        conn.execute(
            "UPDATE ingestion_items SET state = 'failed', error_code = 'indexing_failed' "
            "WHERE job_id = %s",
            (failed_job,),
        )

    path = "/v1/workspace-summary"
    safe_error(client.get(path), 401, "unauthenticated")
    for headers in (ENGINEERING, SUPPORT):
        response = client.get(path, headers=headers)
        assert response.status_code == 200
        summary = response.json()
        validate("WorkspaceSummary", summary)
        assert summary["open_findings"]["freshness"] == (
            1 if headers == ENGINEERING else 0
        )
        for kind, count in summary["open_findings"].items():
            findings = client.get(
                "/v1/issues", params={"kind": kind, "status": "open"}, headers=headers
            )
            assert findings.status_code == 200
            assert findings.json()["next_cursor"] is None
            assert count == len(findings.json()["items"])
        assert [row["id"] for row in summary["failed_ingestions"]] == (
            [failed_job] if headers == ENGINEERING else []
        )

    with connect(settings) as conn:
        conn.execute("DELETE FROM document_grants")
    assert client.get(path, headers=ENGINEERING).json()["failed_ingestions"] == []

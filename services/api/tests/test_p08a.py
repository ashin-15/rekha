import json
from concurrent.futures import ThreadPoolExecutor

from test_ingestion import (
    ENGINEERING,
    SUPPORT,
    accept,
    run_worker,
    safe_error,
    upload,
    validate,
)
from test_p04_development import P02, seed_development_corpus
from test_retrieval import grant_support, ingest

from p03.db import connect
from p08a.claims import extract_claims


def issue_page(client, headers=ENGINEERING, **params):
    response = client.get("/v1/issues", headers=headers, params=params)
    assert response.status_code == 200, response.text
    result = response.json()
    validate("IssuePage", result)
    return result


def test_claim_parser_preserves_exact_spans_scopes_and_dates():
    text = (
        "Production Invoicing permits 100 invoice lookups per batch.\n"
        "Production refunds require one approver through November 30, 2026 UTC.\n"
        "Production refunds require two approvers from December 1, 2026 UTC.\n"
        "Review this cutover checklist by November 19, 2026 at 10:00 UTC."
    )
    claims = extract_claims(text)
    assert [text[item.start : item.end] for item in claims] == [
        "Production Invoicing permits 100 invoice lookups per batch.",
        "Production refunds require one approver through November 30, 2026 UTC.",
        "Production refunds require two approvers from December 1, 2026 UTC.",
        "Review this cutover checklist by November 19, 2026 at 10:00 UTC.",
    ]
    autumn, winter = claims[1:3]
    assert autumn.effective_to == winter.effective_from
    assert autumn.effective_from is None and winter.effective_to is None
    assert claims[0].property == "batch_lookup_cap"
    assert claims[3].property is None and claims[3].review_due_at is not None
    assert (
        extract_claims("Review this checklist by February 31, 2026 at 10:00 UTC.") == []
    )


def test_development_conflicts_and_scope_time_decoys(service):
    _, client = service
    manifest = seed_development_corpus(service)
    result = issue_page(client, kind="conflict", status="open", limit=100)
    actual_pairs = set()
    for issue in result["items"]:
        quotes = set()
        for claim in issue["claims"]:
            response = client.get(
                f"/v1/evidence/{claim['evidence_id']}", headers=ENGINEERING
            )
            assert response.status_code == 200, response.text
            validate("Evidence", response.json())
            quotes.add(response.json()["quote"])
        actual_pairs.add(frozenset(quotes))

    cases = json.loads((P02 / "gold/development.json").read_bytes())["cases"]
    checked = {True: 0, False: 0}
    for case in cases:
        if (
            case["operation_id"] != "listIssues"
            or case["request"].get("kind") != "conflict"
            or "claim_pair" not in case.get("context", {})
        ):
            continue
        labels = case["context"]["claim_pair"]
        expected_pair = frozenset(
            manifest["evidence"][manifest["claims"][label]["evidence_id"]]["quote"]
            for label in labels
        )
        expected = case["expected"]["conflict"]
        checked[expected] += 1
        assert (expected_pair in actual_pairs) is expected, case["id"]
    assert checked == {True: 3, False: 3}

    first = issue_page(client, kind="conflict", status="open", limit=1)
    assert first["next_cursor"]
    second = issue_page(
        client, kind="conflict", status="open", limit=1, cursor=first["next_cursor"]
    )
    assert first["items"] != second["items"]
    safe_error(
        client.get(
            "/v1/issues",
            headers=SUPPORT,
            params={
                "kind": "conflict",
                "status": "open",
                "limit": 1,
                "cursor": first["next_cursor"],
            },
        ),
        422,
        "unprocessable",
    )


def test_freshness_requires_explicit_due_date_and_active_evidence(service):
    settings, client = service
    ingest(
        client,
        "# Synthetic checklist\n\nReview this cutover checklist by January 1, 2020 at 10:00 UTC.",
        "review_due",
    )
    page = issue_page(client, kind="freshness", status="open", limit=100)
    [finding] = [item for item in page["items"] if item["rule"] == "review_due"]
    validate("FreshnessIssue", finding)
    [citation] = finding["evidence_ids"]
    evidence = client.get(f"/v1/evidence/{citation}", headers=ENGINEERING)
    assert evidence.status_code == 200
    assert "January 1, 2020" in evidence.json()["quote"]

    with connect(settings) as conn:
        conn.execute(
            "DELETE FROM document_grants WHERE principal_id = 'engineering' "
            "AND document_id IN (SELECT id FROM documents WHERE source_key = 'review_due')"
        )
    assert all(
        item["id"] != finding["id"]
        for item in issue_page(client, kind="freshness", limit=100)["items"]
    )


def test_reviews_are_scoped_atomic_and_auditable(service):
    settings, client = service
    ingest(
        client,
        "The proposed Production Checkout service would depend on Production Identity if approved.",
        "proposal_accept",
    )
    ingest(
        client,
        "The proposed Production Billing service would depend on Production Identity if approved.",
        "proposal_reject",
    )
    grant_support(settings, "proposal_accept")
    page = issue_page(client, kind="edge_review", status="open", limit=100)
    by_source = {}
    with connect(settings) as conn:
        document_keys = {
            str(row["id"]): row["source_key"]
            for row in conn.execute(
                "SELECT id, source_key FROM documents WHERE source_key = ANY(%s)",
                (["proposal_accept", "proposal_reject"],),
            ).fetchall()
        }
    for issue in page["items"]:
        citation = client.get(
            f"/v1/evidence/{issue['edge']['evidence_ids'][0]}", headers=ENGINEERING
        ).json()
        by_source[document_keys[citation["source"]["document_id"]]] = issue
    assert len(by_source) == 2
    accepted = by_source["proposal_accept"]
    rejected = by_source["proposal_reject"]

    support_denial = client.post(
        f"/v1/issues/{accepted['id']}/reviews",
        headers=SUPPORT,
        json={"decision": "accept", "reason": "Support is read-only."},
    )
    safe_error(support_denial, 403, "forbidden")

    def submit(decision):
        return client.post(
            f"/v1/issues/{accepted['id']}/reviews",
            headers=ENGINEERING,
            json={"decision": decision, "reason": f"Concurrent {decision} review."},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(submit, ("accept", "reject")))
    assert sorted(response.status_code for response in responses) == [201, 409]
    winner = next(response for response in responses if response.status_code == 201)
    validate("Review", winner.json())
    repeat = submit("accept")
    safe_error(repeat, 409, "conflict")

    rejected_response = client.post(
        f"/v1/issues/{rejected['id']}/reviews",
        headers=ENGINEERING,
        json={"decision": "reject", "reason": "Evidence does not support this edge."},
    )
    assert rejected_response.status_code == 201, rejected_response.text
    validate("Review", rejected_response.json())

    reviewed = issue_page(client, kind="edge_review", limit=100)["items"]
    statuses = {item["id"]: item["review_status"] for item in reviewed}
    accepted_status = (
        "accepted" if winner.json()["decision"] == "accept" else "rejected"
    )
    assert statuses[accepted["id"]] == accepted_status
    assert statuses[rejected["id"]] == "rejected"

    with connect(settings) as conn:
        conn.execute(
            "DELETE FROM document_grants WHERE principal_id = 'engineering' "
            "AND document_id IN (SELECT id FROM documents WHERE source_key = 'proposal_accept')"
        )
    hidden = client.post(
        f"/v1/issues/{accepted['id']}/reviews",
        headers=ENGINEERING,
        json={"decision": "accept", "reason": "No longer visible."},
    )
    safe_error(hidden, 404, "not_found")


def test_ownership_gap_uses_workspace_ownership_and_visible_system_evidence(service):
    settings, client = service
    ingest(
        client,
        "# Receipt dependency\n\nProduction Receipt API depends on Production Billing API.",
        "receipt-relationship",
    )
    assert issue_page(client, SUPPORT, kind="ownership_gap")["items"] == []
    grant_support(settings, "receipt-relationship")
    support_gaps = issue_page(client, SUPPORT, kind="ownership_gap")["items"]
    receipt = next(item for item in support_gaps if "Receipt" in item["message"])
    validate("OwnershipGapIssue", receipt)
    assert receipt["id"] not in {item["id"] for item in issue_page(client)["items"]}
    assert receipt["id"] in {
        item["id"] for item in issue_page(client, include_ownership_gaps=True)["items"]
    }
    citation = client.get(f"/v1/evidence/{receipt['evidence_ids'][0]}", headers=SUPPORT)
    assert citation.status_code == 200
    assert "Receipt API" in citation.json()["quote"]
    reviewed = client.post(
        f"/v1/issues/{receipt['id']}/reviews",
        headers=ENGINEERING,
        json={"decision": "accept", "reason": "Route this gap to platform operations."},
    )
    assert reviewed.status_code == 201, reviewed.text
    assert receipt["id"] in {
        item["id"]
        for item in issue_page(
            client, SUPPORT, kind="ownership_gap", status="accepted"
        )["items"]
    }

    ingest(
        client,
        "# Restricted assignment\n\nIdentity Team owns Production Receipt API.",
        "receipt-owner",
    )
    owner_findings = issue_page(client, SUPPORT, kind="ownership_gap")["items"]
    assert {item["id"] for item in owner_findings} == {
        item["id"] for item in support_gaps if item["id"] != receipt["id"]
    }
    summary = client.get("/v1/workspace-summary", headers=SUPPORT)
    assert summary.status_code == 200
    assert summary.json()["open_findings"]["ownership_gap"] == len(owner_findings)


def test_unlinked_catalog_system_has_citable_ownership_gap(service):
    _, client = service
    snapshot = b"""version: '1'
catalog: example
environment: production
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata: {name: receipt-svc, namespace: ledger}
spec: {}
"""
    accept(upload(client, "backstage_yaml", snapshot))
    run_worker()
    [gap] = issue_page(client, kind="ownership_gap")["items"]
    assert "component:ledger/receipt-svc" in gap["message"]
    result = client.get(f"/v1/evidence/{gap['evidence_ids'][0]}", headers=ENGINEERING)
    assert result.status_code == 200
    assert "receipt-svc" in result.json()["quote"]

from hashlib import sha256
from uuid import uuid4

import pytest
from test_ingestion import (
    ENGINEERING,
    SUPPORT,
    accept,
    run_worker,
    safe_error,
    upload,
    validate,
)

from p03 import worker
from p03.db import connect, migrate
from p04 import questions


def ingest(client, text, key, source_format="markdown"):
    accept(upload(client, source_format, text.encode(), key))
    run_worker()


def search(client, query, headers=ENGINEERING, limit=10, *, origin=None):
    payload = {"query": query, "limit": limit}
    if origin is not None:
        payload["origin"] = origin
    response = client.post("/v1/search", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    data = response.json()
    validate("SearchResult", data)
    assert [item["rank"] for item in data["hits"]] == list(
        range(1, len(data["hits"]) + 1)
    )
    return [item["evidence"] for item in data["hits"]]


def ask(client, question, headers=ENGINEERING):
    response = client.post(
        "/v1/questions", json={"question": question}, headers=headers
    )
    assert response.status_code == 200, response.text
    data = response.json()
    validate("QuestionResult", data)
    return data


def evidence(client, evidence_id, headers=ENGINEERING):
    return client.get(f"/v1/evidence/{evidence_id}", headers=headers)


def grant_support(settings, key):
    with connect(settings) as conn:
        conn.execute(
            """
            INSERT INTO document_grants (document_id, principal_id)
            SELECT id, 'support' FROM documents WHERE workspace = 'demo' AND source_key = %s
            """,
            (key,),
        )


def test_exact_cited_unicode_passage_and_replacement(service):
    _, client = service
    raw = (
        "# Synthetic policy 🧪\r\n\r\nThe Receipt delivery window is fourteen days.\r\n"
    )
    ingest(client, raw, "receipt")
    [first] = search(client, "receipt delivery window")
    answer = ask(client, "What is the Receipt delivery window?")
    assert answer["status"] == "answered"
    [claim] = answer["claims"]
    assert claim == {
        "text": "The Receipt delivery window is fourteen days.",
        "evidence_ids": [first["id"]],
    }
    assert answer["evidence"] == [first]
    exact = evidence(client, first["id"])
    assert exact.status_code == 200
    validate("Evidence", exact.json())
    assert exact.json() == first
    canonical = raw.replace("\r\n", "\n")
    locator = first["locator"]
    assert canonical[locator["start_char"] : locator["end_char"]] == first["quote"]
    assert locator["start_line"] == 1 and locator["end_line"] == 3
    assert first["source"]["content_sha256"] == sha256(raw.encode()).hexdigest()

    ingest(client, raw.replace("fourteen", "seven"), "receipt")
    [second] = search(client, "receipt delivery window")
    assert second["source"]["document_id"] == first["source"]["document_id"]
    assert second["source"]["version_id"] != first["source"]["version_id"]
    assert second["id"] != first["id"]
    assert "fourteen" not in second["quote"]
    assert ask(client, "What is the Receipt delivery window?")["evidence"] == [second]
    assert safe_error(evidence(client, first["id"]), 404, "not_found") == safe_error(
        evidence(client, f"ev_{uuid4().hex}"), 404, "not_found"
    )


def test_stems_and_trigrams_supply_independent_search_matches(service):
    _, client = service
    ingest(client, "The optics guide describes the sky.", "optics")
    ingest(client, "The workflow schedules stewardship reminders.", "schedules")
    assert search(client, "skies", limit=1)[0]["source"]["title"] == "optics"
    assert search(client, "stewardshhip", limit=1)[0]["source"]["title"] == "schedules"
    assert search(client, "zzzzqqqq", limit=1) == []


def test_roles_filter_ranking_answers_and_evidence(service):
    settings, client = service
    ingest(client, "The Restricted invoice routing code is RUBY-671.", "restricted")
    ingest(client, "The Support handbook lists ticket escalation hours.", "handbook")
    grant_support(settings, "handbook")
    [restricted] = search(client, "RUBY-671")
    assert search(client, "RUBY-671", headers=SUPPORT) == []
    assert search(client, "ticket escalation", headers=SUPPORT)
    assert (
        ask(client, "What is the Restricted invoice routing code?")["status"]
        == "answered"
    )
    denied = ask(
        client, "What is the Restricted invoice routing code?", headers=SUPPORT
    )
    absent = ask(
        client, "What is the unrelated quasar calibration value?", headers=SUPPORT
    )
    assert {key: value for key, value in denied.items() if key != "duration_ms"} == {
        key: value for key, value in absent.items() if key != "duration_ms"
    }
    assert safe_error(
        evidence(client, restricted["id"], SUPPORT), 404, "not_found"
    ) == safe_error(evidence(client, f"ev_{uuid4().hex}", SUPPORT), 404, "not_found")


def test_answers_abstain_when_grant_is_revoked_during_extraction(service, monkeypatch):
    settings, client = service
    ingest(client, "The Support handbook rotation interval is four weeks.", "handbook")
    grant_support(settings, "handbook")
    [allowed] = search(client, "rotation interval", headers=SUPPORT)
    original = questions._extract

    def revoke_after_extract(question, passages):
        claim = original(question, passages)
        assert claim is not None
        with connect(settings) as conn:
            conn.execute("DELETE FROM document_grants WHERE principal_id = 'support'")
        return claim

    monkeypatch.setattr(questions, "_extract", revoke_after_extract)
    answer = ask(
        client, "What is the Support handbook rotation interval?", headers=SUPPORT
    )
    assert answer["status"] == "abstained"
    assert answer["reason"] == "insufficient_evidence"
    assert search(client, "rotation interval", headers=SUPPORT) == []
    safe_error(evidence(client, allowed["id"], SUPPORT), 404, "not_found")


def test_holds_back_unsupported_answers_even_with_related_search_hits(service):
    _, client = service
    ingest(
        client,
        "The production Auth API issues legacy session tokens before cutover.",
        "auth",
    )
    assert search(client, "production token fallback cache expiry")
    answer = ask(client, "What is the production token fallback cache expiry?")
    assert answer["status"] == "abstained"
    assert answer["reason"] == "insufficient_evidence"
    assert "evidence" not in answer and "claims" not in answer


def test_contract_errors_and_authentication_precede_retrieval(service):
    _, client = service
    response = client.post(
        "/v1/questions", content="{", headers={"Content-Type": "application/json"}
    )
    safe_error(response, 401, "unauthenticated")
    assert response.headers["WWW-Authenticate"] == "Bearer"
    safe_error(
        client.post(
            "/v1/questions",
            content="{",
            headers={**ENGINEERING, "Content-Type": "application/json"},
        ),
        400,
        "invalid_request",
    )
    safe_error(
        client.post(
            "/v1/search", json={"query": "term", "limit": True}, headers=ENGINEERING
        ),
        422,
        "unprocessable",
    )
    safe_error(
        client.post(
            "/v1/search",
            json={"query": "term", "workspace": "other"},
            headers=ENGINEERING,
        ),
        422,
        "unprocessable",
    )
    safe_error(evidence(client, "wrong.id"), 422, "unprocessable")


@pytest.mark.parametrize("service", ["p03_only"], indirect=True)
def test_migration_backfills_preexisting_chunks_and_keeps_identifiers(
    service, monkeypatch
):
    settings, client = service
    accept(
        upload(
            client,
            "markdown",
            b"The historical handbook describes indexing. Production Build depends on Production Cache.",
            "old",
        )
    )
    with monkeypatch.context() as legacy:
        legacy.setattr(worker, "index_version", lambda _conn, _id, _text: None)
        lease = worker.claim(settings)
        assert lease is not None
        worker.process(settings, lease)
    with connect(settings) as conn:
        old_id = conn.execute("SELECT id FROM evidence_chunks").fetchone()["id"]
    migrate(settings)
    migrate(settings)
    [result] = search(client, "historical handbook")
    assert result["chunk_id"] == str(old_id)
    assert result["quote"].startswith("The historical handbook describes indexing.")
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS n FROM graph_assertions").fetchone()["n"]
            == 1
        )


def test_compound_questions_require_every_claim_to_be_supported(service):
    _, client = service
    ingest(client, "The backup retention window is twelve weeks.", "retention")
    ingest(client, "The archive recovery code is OCEAN-23.", "recovery")
    answer = ask(
        client,
        "What is the backup retention window and what is the archive recovery code?",
    )
    assert answer["status"] == "answered"
    assert [claim["text"] for claim in answer["claims"]] == [
        "The backup retention window is twelve weeks.",
        "The archive recovery code is OCEAN-23.",
    ]
    assert len(answer["evidence"]) == 2
    assert (
        ask(
            client,
            "What is the backup retention window and what is the migration launch date?",
        )["status"]
        == "abstained"
    )


def test_competing_named_destinations_cause_abstention(service):
    _, client = service
    ingest(
        client, "Production translation requests enter the Linguistics queue.", "guide"
    )
    ingest(
        client,
        "Production translation requests enter the Localization queue.",
        "notice",
    )
    assert (
        ask(client, "Which queue receives production translation requests?")["status"]
        == "abstained"
    )


def test_conflict_reason_requires_two_current_visible_values(service):
    settings, client = service
    production = "The production Checkout checkout retry window is 2 minutes."
    sandbox = production.replace("production", "sandbox").replace("2", "4")
    competing = production.replace("2", "5")
    question = "What is the single current production Checkout checkout retry window?"
    ingest(client, production, "primary")
    ingest(client, sandbox, "sandbox")
    grant_support(settings, "primary")
    grant_support(settings, "sandbox")
    assert ask(client, question)["reason"] == "insufficient_evidence"

    ingest(client, competing, "competing")
    assert ask(client, question)["reason"] == "conflicting_evidence"
    assert ask(client, question, SUPPORT)["reason"] == "insufficient_evidence"

    grant_support(settings, "competing")
    result = ask(client, question, SUPPORT)
    assert result["reason"] == "conflicting_evidence"
    assert "claims" not in result and "evidence" not in result

    ingest(client, "The competing window guidance has been withdrawn.", "competing")
    assert ask(client, question, SUPPORT)["reason"] == "insufficient_evidence"


def test_scope_reason_requires_visible_alias_and_competing_environments(service):
    settings, client = service
    ingest(client, "Production Alpha depends on Production Beta for tokens.", "primary")
    ingest(client, "Sandbox Alpha depends on Sandbox Beta for tokens.", "sandbox")
    ingest(
        client,
        "Support notes use the alias Common for both Production Alpha and Sandbox Alpha; the environment distinguishes them.",
        "alias",
    )
    question = "Which environment does the unqualified Common alias refer to?"
    assert ask(client, question)["reason"] == "scope_required"
    grant_support(settings, "primary")
    grant_support(settings, "sandbox")
    assert ask(client, question, SUPPORT)["reason"] == "insufficient_evidence"

    grant_support(settings, "alias")
    result = ask(client, question, SUPPORT)
    assert result["reason"] == "scope_required"
    assert "claims" not in result and "evidence" not in result

    ingest(client, "The sandbox workflow has been withdrawn.", "sandbox")
    assert ask(client, question, SUPPORT)["reason"] == "insufficient_evidence"


def test_compound_schedule_does_not_borrow_a_replay_from_another_service(service):
    _, client = service
    ingest(
        client, "Production Data Export first runs at 04:00 UTC on weekdays.", "time"
    )
    ingest(
        client,
        "Use Operations Review queue to request a Metrics Export replay.",
        "replay",
    )
    question = (
        "When does Data Export first run on weekdays and how is a replay requested?"
    )
    assert ask(client, question)["reason"] == "insufficient_evidence"

    ingest(
        client,
        "Use Operations Review queue to request a Sandbox Data Export replay.",
        "replay",
    )
    assert ask(client, question)["reason"] == "insufficient_evidence"

    ingest(
        client,
        "Use Operations Review queue to request a Production Data Export replay.",
        "replay",
    )
    assert ask(client, question)["status"] == "answered"


def test_maintainer_answer_needs_same_scope_and_both_visible_sources(service):
    settings, client = service
    dependency = (
        "Production Dispatch Desk depends on Production Delivery Policy "
        "to decide whether a shipment can be sent."
    )
    maintainer = "Logistics Operations maintains Production Delivery Policy."
    question = "Who maintains the policy that Production Dispatch Desk depends on?"
    ingest(client, dependency, "dependency")
    ingest(client, maintainer.replace("Production", "Sandbox"), "sandbox")
    ingest(
        client,
        f"The team is checking whether {maintainer}",
        "unconfirmed",
    )
    assert ask(client, question)["status"] == "abstained"

    ingest(client, maintainer, "maintainer")
    grant_support(settings, "dependency")
    grant_support(settings, "sandbox")
    assert ask(client, question, SUPPORT)["status"] == "abstained"
    grant_support(settings, "maintainer")
    result = ask(client, question, SUPPORT)
    assert [item["text"] for item in result["claims"]] == [dependency, maintainer]
    assert len(result["evidence"]) == 2


def test_change_contrast_requires_a_visible_consumer_of_the_continuing_flow(service):
    settings, client = service
    change = "The Production Identity API will stop issuing legacy signed credentials during the planned migration."
    continuity = "The Staging Identity API keeps its legacy credential flow for test accounts during this change."
    consumer = "During validation, the staging Fulfillment service requests a legacy signed credential from the Staging Identity API."
    question = (
        "How do production and staging Identity behavior differ during the migration, "
        "and what still uses the staging credential?"
    )
    ingest(client, f"{change}\n{continuity}", "migration")
    ingest(client, consumer.replace("signed", "unsigned"), "other-flow")
    assert ask(client, question)["status"] == "abstained"

    ingest(client, consumer, "consumer")
    grant_support(settings, "migration")
    assert ask(client, question, SUPPORT)["status"] == "abstained"
    grant_support(settings, "consumer")
    result = ask(client, question, SUPPORT)
    assert [item["text"] for item in result["claims"]] == [change, continuity, consumer]


def test_retention_followup_is_bound_to_dependency_output_and_consumer(service):
    _, client = service
    dependency = "Production Report Archive depends on Production Event Feed for daily summaries."
    retention = "Production Report Archive retains daily summaries for 3 months."
    question = "What does the archive need from Event Feed, and how long are the resulting summaries retained?"
    ingest(client, dependency, "dependency")
    ingest(client, retention.replace("Production", "Sandbox"), "sandbox")
    ingest(client, retention.replace("daily", "monthly"), "other-output")
    assert ask(client, question)["status"] == "abstained"

    ingest(client, retention, "retention")
    assert [item["text"] for item in ask(client, question)["claims"]] == [
        dependency,
        retention,
    ]


def test_causal_answer_requires_all_links_to_share_the_requested_scope(service):
    _, client = service
    ingest(
        client,
        "The Staging Identity Hub will stop providing signed credentials during the planned shutdown.",
        "identity",
    )
    ingest(
        client,
        "When an operator views task state in the staging Review Console, "
        "the console reads the state from the staging Requests service.",
        "review",
    )
    dependency = (
        "In staging, the Requests service retrieves a signed credential from the "
        "Staging Identity Hub before it returns task state."
    )
    ingest(client, dependency.replace("In staging", "In production"), "requests")
    question = "Why could the Staging Identity Hub shutdown affect the Review Console task view?"
    assert ask(client, question)["status"] == "abstained"

    ingest(client, dependency, "requests")
    answer = ask(client, question)
    assert answer["status"] == "answered"
    assert len(answer["claims"]) == 3
    assert len(answer["evidence"]) == 3


def test_conditional_route_does_not_answer_a_different_case(service):
    _, client = service
    ingest(
        client,
        "When the scan summary is available, production scan summary escalations enter the Scanner Support queue.",
        "routes",
    )
    ingest(
        client,
        "If scan summary is unavailable, tell the operator that Support will follow up after the scan is verified.",
        "template",
    )
    question = "Which queue receives an unavailable scan summary escalation and what can Support tell the operator?"
    assert ask(client, question)["status"] == "abstained"

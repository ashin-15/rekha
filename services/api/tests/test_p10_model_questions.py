import json
from unittest.mock import Mock

import pytest
from test_ingestion import SUPPORT, safe_error
from test_p04_development import P02, seed_development_corpus
from test_retrieval import ask, evidence, grant_support, ingest, search

from p03.db import connect
from p03.intake import IntakeError
from p04 import model_questions
from p04.model_questions import GroqModel, LocalModel

MODES = ("retrieval-only", "graph-assisted")
QUESTION = "What depends on Production Identity for synthetic tokens?"
VISIBLE = "Production Checkout depends on Production Identity for synthetic tokens."
GRAPH = (
    "Production Identity depends on Production Directory for synthetic user records."
)
SUPERSEDED = "Production Identity depends on Production Amber for OLD-172."
PRIVATE = "Production Identity depends on Production Garnet for PRIVATE-192."
WRONG_SCOPE = "Sandbox Checkout depends on Sandbox Identity for SANDBOX-132."


def enable(monkeypatch, mode):
    monkeypatch.setenv("AIGNITE_EXPERIMENT_ANSWER_MODE", mode)
    monkeypatch.setenv("AIGNITE_EXPERIMENT_OLLAMA_MODEL", "synthetic-test")


@pytest.mark.parametrize("mode", MODES)
def test_model_context_filters_grants_and_versions_and_returns_exact_citation(
    service, monkeypatch, mode
):
    settings, client = service
    ingest(client, VISIBLE, "checkout")
    ingest(client, SUPERSEDED, "identity")
    [old] = search(client, "OLD-172")
    ingest(client, GRAPH, "identity")
    ingest(client, PRIVATE, "restricted")
    [restricted] = search(client, "PRIVATE-192")
    for key in ("checkout", "identity"):
        grant_support(settings, key)
    enable(monkeypatch, mode)

    def select(model, question, context):
        assert model.mode == mode
        assert question == QUESTION
        assert not ({SUPERSEDED, PRIVATE} & {row["text"] for row in context})
        row = next(row for row in context if row["text"] == VISIBLE)
        return [row["id"]], {}

    monkeypatch.setattr(LocalModel, "select", select)
    answer = ask(client, QUESTION, SUPPORT)
    [citation] = answer["evidence"]
    assert answer["claims"] == [{"text": VISIBLE, "evidence_ids": [citation["id"]]}]
    assert evidence(client, citation["id"], SUPPORT).json() == citation
    assert citation["quote"] == VISIBLE
    for denied in (old, restricted):
        safe_error(evidence(client, denied["id"], SUPPORT), 404, "not_found")


def test_graph_supplies_an_authorized_second_hop_missing_from_lexical_retrieval(
    service, monkeypatch
):
    settings, client = service
    ingest(client, VISIBLE, "checkout")
    second_hop = "Production Identity depends on Production Directory."
    ingest(client, second_hop, "identity")
    ingest(client, WRONG_SCOPE, "sandbox")
    for key in ("checkout", "identity", "sandbox"):
        grant_support(settings, key)
    for index in range(10):
        key = f"checkout-note-{index}"
        ingest(client, f"Production Checkout has synthetic checklist {index}.", key)
        grant_support(settings, key)
    question = "Explain Production Checkout."

    def select(model, actual, context):
        assert actual == question
        texts = {row["text"] for row in context}
        assert (second_hop in texts) is (model.mode == "graph-assisted")
        assert WRONG_SCOPE not in texts or model.mode == "retrieval-only"
        return [], {}

    monkeypatch.setattr(LocalModel, "select", select)
    for mode in MODES:
        enable(monkeypatch, mode)
        assert ask(client, question, SUPPORT)["reason"] == "insufficient_evidence"


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("change", ("revoked", "replaced"))
def test_model_discards_context_that_changes_during_inference(
    service, monkeypatch, mode, change
):
    settings, client = service
    ingest(client, VISIBLE, "checkout")
    ingest(client, GRAPH, "identity")
    for key in ("checkout", "identity"):
        grant_support(settings, key)
    enable(monkeypatch, mode)

    def select(_model, _, context):
        assert {VISIBLE, GRAPH} <= {row["text"] for row in context}
        row = next(row for row in context if row["text"] == VISIBLE)
        # Remove another excerpt that the model may have used to interpret
        # the selected evidence even though it did not cite that excerpt.
        if change == "replaced":
            ingest(client, "Identity documentation is under revision.", "identity")
        else:
            with connect(settings) as conn:
                conn.execute(
                    """DELETE FROM document_grants USING documents
                    WHERE documents.id = document_grants.document_id
                    AND documents.source_key = 'identity' AND principal_id = 'support'"""
                )
        return [row["id"]], {}

    monkeypatch.setattr(LocalModel, "select", select)
    assert ask(client, QUESTION, SUPPORT)["reason"] == "insufficient_evidence"


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("selection", (None, [], [1, 1], [0], [999]))
def test_unusable_model_selection_abstains(service, monkeypatch, mode, selection):
    settings, client = service
    ingest(client, VISIBLE, "checkout")
    grant_support(settings, "checkout")
    enable(monkeypatch, mode)
    monkeypatch.setattr(LocalModel, "select", lambda *_: (selection, {}))
    assert ask(client, QUESTION, SUPPORT)["reason"] == "insufficient_evidence"


@pytest.mark.parametrize("mode", MODES)
def test_provider_failure_uses_generic_contract_error(service, monkeypatch, mode):
    settings, client = service
    ingest(client, VISIBLE, "checkout")
    grant_support(settings, "checkout")
    enable(monkeypatch, mode)

    def unavailable(*_):
        raise IntakeError(503)

    monkeypatch.setattr(LocalModel, "select", unavailable)
    response = client.post(
        "/v1/questions", json={"question": QUESTION}, headers=SUPPORT
    )
    safe_error(response, 503, "unavailable")


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(
    ("question", "nearby_fact"),
    [
        (
            "What is the fallback token cache expiry in production?",
            "The production legacy session token lifetime is 60 minutes.",
        ),
        (
            "What is the guaranteed maximum latency for the new Auth flow?",
            "The new Auth flow observed a median latency of six milliseconds.",
        ),
        (
            "What marker does Finance Ledger give unmatched settlements?",
            "The Finance Ledger team investigates unmatched settlements.",
        ),
    ],
)
def test_valid_model_selection_cannot_substitute_a_nearby_fact(
    service, monkeypatch, mode, question, nearby_fact
):
    settings, client = service
    ingest(client, nearby_fact, "visible")
    grant_support(settings, "visible")
    enable(monkeypatch, mode)
    calls = []

    def select(_model, _, context):
        row = next(row for row in context if row["text"] == nearby_fact)
        calls.append(row["id"])
        return [row["id"]], {}

    monkeypatch.setattr(LocalModel, "select", select)
    assert ask(client, question, SUPPORT)["reason"] == "insufficient_evidence"
    assert len(calls) == 1


@pytest.mark.parametrize("mode", MODES)
def test_g1_proof_groups_require_model_selection_and_cite_the_full_proof(
    service, monkeypatch, mode
):
    _, client = service
    manifest = seed_development_corpus(service)
    enable(monkeypatch, mode)
    records = {row["version_id"]: row for row in manifest["records"]}
    development = json.loads((P02 / "gold/development.json").read_text())["cases"]
    cases = {case["id"]: case for case in development}
    seen = []
    accept = True

    def select(_model, question, context):
        seen.append(question)
        assert len(context) == 1
        [candidate] = context
        assert candidate["id"] == 1
        assert [row["text"] for row in candidate["evidence_set"]] == expected_quotes
        return [1] if accept else [], {}

    monkeypatch.setattr(LocalModel, "select", select)
    for identifier in ("P02-D03", "P02-X01"):
        case = cases[identifier]
        question = case["request"]["question"]
        expected_spans = [
            manifest["evidence"][key]
            for claim in case["expected"]["claims"]
            for key in claim["evidence_ids"]
        ]
        expected_quotes = [span["quote"] for span in expected_spans]
        accept = True
        answered = ask(client, question)
        assert answered["status"] == "answered"
        assert [claim["text"] for claim in answered["claims"]] == expected_quotes
        by_id = {citation["id"]: citation for citation in answered["evidence"]}
        for claim, span in zip(answered["claims"], expected_spans, strict=True):
            [key] = claim["evidence_ids"]
            citation = by_id[key]
            assert citation == evidence(client, key).json()
            assert (
                citation["source"]["content_sha256"]
                == records[span["version_id"]]["content_sha256"]
            )
        accept = False
        assert ask(client, question)["reason"] == "insufficient_evidence"
    assert len(seen) == 4


@pytest.mark.parametrize(
    ("content", "expected"),
    [('{"accept": true}', [1]), ('{"accept": false}', []), ('{"accept": 1}', None)],
)
def test_group_provider_decision_uses_a_strict_boolean(monkeypatch, content, expected):
    connection = Mock()
    response = connection.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps(
        {
            "done": True,
            "done_reason": "stop",
            "message": {"content": content},
            "prompt_eval_count": 50,
            "eval_count": 5,
        }
    ).encode()
    monkeypatch.setattr(
        model_questions, "HTTPConnection", Mock(return_value=connection)
    )
    ids, usage = LocalModel("retrieval-only", "test", 11436).select(
        "What does this change affect?", [{"id": 1, "evidence_set": [{"text": "test"}]}]
    )
    payload = json.loads(connection.request.call_args.args[2])
    model_questions.HTTPConnection.assert_called_once_with(
        "127.0.0.1", 11436, timeout=60
    )
    assert payload["format"]["properties"]["accept"]["type"] == "boolean"
    assert ids == expected
    assert usage == {"prompt_eval_count": 50, "eval_count": 5}


def test_groq_configuration_and_selection(monkeypatch):
    monkeypatch.setenv("AIGNITE_EXPERIMENT_ANSWER_MODE", "retrieval-only")
    monkeypatch.setenv("AIGNITE_EXPERIMENT_MODEL_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-key")
    connection = Mock()
    response = connection.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps(
        {
            "choices": [
                {"finish_reason": "stop", "message": {"content": '{"ids":[1]}'}}
            ],
            "usage": {"prompt_tokens": 42, "completion_tokens": 7},
        }
    ).encode()
    monkeypatch.setattr(
        model_questions, "HTTPSConnection", Mock(return_value=connection)
    )
    model = LocalModel.from_env()
    assert isinstance(model, GroqModel)
    assert "synthetic-key" not in repr(model)
    ids, usage = model.select("Which color?", [{"id": 1, "text": "Amber."}])
    assert ids == [1]
    assert usage == {"prompt_eval_count": 42, "eval_count": 7}
    method, path, raw, headers = connection.request.call_args.args
    assert (method, path) == ("POST", "/openai/v1/chat/completions")
    assert headers["Authorization"] == "Bearer synthetic-key"
    assert json.loads(raw)["response_format"]["json_schema"]["strict"] is True
    connection.close.assert_called_once()


def test_groq_requires_key_and_rejects_provider_failure(monkeypatch):
    monkeypatch.setenv("AIGNITE_EXPERIMENT_ANSWER_MODE", "retrieval-only")
    monkeypatch.setenv("AIGNITE_EXPERIMENT_MODEL_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(IntakeError):
        LocalModel.from_env()
    connection = Mock()
    connection.getresponse.return_value.status = 401
    monkeypatch.setattr(
        model_questions, "HTTPSConnection", Mock(return_value=connection)
    )
    with pytest.raises(IntakeError):
        GroqModel("retrieval-only", "test", "key").select("question", [])
    connection.close.assert_called_once()

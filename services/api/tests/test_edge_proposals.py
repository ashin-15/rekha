import json
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from uuid import UUID

import pytest
from test_graph import entities, graph
from test_impact import checked, request
from test_ingestion import ENGINEERING, SUPPORT, run_worker, safe_error, validate
from test_retrieval import evidence, grant_support, ingest

from p03.config import Principal
from p03.db import connect
from p04.graph_context import graph_ids
from p06.proposal_model import Candidate, ModelResult
from p06.proposal_model import validate as validate_prediction
from p06.proposals import _claim, metrics, pin_model, process_one

ONE = "Production Aurora relies on Production Pulsar for signing material."
TWO = "Production Aurora obtains its mandatory signing material from Production Pulsar."
THREE = "Production Pulsar supplies Production Aurora with its required certificate."
OWNERSHIP = "Platform Team owns and maintains Production Dusk for the entire lifecycle."
ANCHOR = "Production Beacon depends on Production Pulsar for tests."


def candidate(
    quote, source="Production Aurora", target="Production Pulsar", relation="depends_on"
):
    return {
        "quote": quote,
        "source": source,
        "target": target,
        "relation": relation,
        "environment": "production",
    }


@pytest.fixture
def ollama(monkeypatch):
    calls, answers = [], {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            assert self.path == "/api/chat"
            config = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert config["model"] == "synthetic-model"
            assert config["stream"] is False
            text = json.loads(config["messages"][1]["content"])["source"]
            calls.append(text)
            predictions = answers.get(text, [])
            value = {
                "done": True,
                "done_reason": "stop",
                "prompt_eval_count": 43,
                "eval_count": 11,
                "message": {"content": json.dumps({"proposals": predictions})},
            }
            raw = json.dumps(value).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        monkeypatch.setenv(
            "AIGNITE_EDGE_PROPOSALS_OLLAMA_URL",
            f"http://127.0.0.1:{server.server_port}",
        )
        monkeypatch.setenv("AIGNITE_EDGE_PROPOSALS_MODEL", "synthetic-model")
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield calls, answers
        finally:
            server.shutdown()
            thread.join(timeout=5)


def issues(client, headers=ENGINEERING):
    response = client.get("/v1/issues?kind=edge_review&status=open", headers=headers)
    assert response.status_code == 200, response.text
    data = response.json()
    validate("IssuePage", data)
    return data["items"]


def review(client, issue, decision, headers=ENGINEERING):
    return client.post(
        f"/v1/issues/{issue['id']}/reviews",
        headers=headers,
        json={"decision": decision, "reason": "Reviewed exact documented support."},
    )


def propose_batch(client, settings, principal):
    [root] = entities(client, query="Pulsar")["items"]
    graph_view = graph(client, root["id"])
    report = checked(request(client, root["id"]))
    votes = graph_ids(settings, principal, "Production Pulsar", [], 10)
    return graph_view, report, votes


def test_full_model_review_lifecycle(service, ollama, monkeypatch):
    settings, client = service
    calls, answer = ollama
    answer |= {
        ANCHOR: [candidate(ANCHOR, source="Production Beacon")],
        ONE: [
            candidate(ONE),
            candidate(ONE),
            candidate(ONE, target="Production Unknown"),
        ],
        TWO: [candidate(TWO)],
        THREE: [candidate(THREE)],
    }
    principal = Principal("engineering", can_ingest=True)
    ingest(client, ANCHOR, "anchor")
    ingest(client, ONE, "one")
    ingest(client, TWO, "two")
    assert not calls
    baseline = propose_batch(client, settings, principal)

    monkeypatch.setenv("AIGNITE_EDGE_PROPOSALS_ENABLED", "true")
    for _ in range(4):
        run_worker()
    assert sorted(calls) == sorted([ANCHOR, ONE, TWO])
    assert propose_batch(client, settings, principal) == baseline
    assert entities(client, query="Aurora")["items"] == []

    by_quote = {
        evidence(client, item["edge"]["evidence_ids"][0]).json()["quote"]: item
        for item in issues(client)
    }
    first, second = by_quote[ONE], by_quote[TWO]
    assert first["id"] != second["id"]
    assert first["edge"]["id"] == second["edge"]["id"]
    assert not issues(client, SUPPORT)
    grant_support(settings, "one")
    assert [first["id"]] == [item["id"] for item in issues(client, SUPPORT)]
    safe_error(review(client, first, "accept", SUPPORT), 403, "forbidden")
    assert review(client, first, "accept").status_code == 201
    assert review(client, second, "accept").status_code == 201

    graph_view, report, votes = propose_batch(client, settings, principal)
    [edge] = [edge for edge in graph_view["edges"] if edge["id"] == first["edge"]["id"]]
    assert set(edge["evidence_ids"]) == {
        first["edge"]["evidence_ids"][0],
        second["edge"]["evidence_ids"][0],
    }
    assert len(report["paths"]) > len(baseline[1]["paths"])
    assert len(votes) > len(baseline[2])
    assert not issues(client)
    review_counts = metrics(settings)["review_counts"]
    assert review_counts == {"open": 0, "accepted": 2, "rejected": 0}
    by_title = {row["source_title"]: row for row in metrics(settings)["jobs"]}
    assert [
        by_title["one"][key]
        for key in ("proposals", "invalid", "duplicates", "inserted")
    ] == [3, 1, 1, 1]
    assert by_title["one"]["calls"][0]["prompt_eval_count"] == 43

    with connect(settings) as conn:
        conn.execute("DELETE FROM document_grants WHERE principal_id = 'support'")
    run_worker()
    assert len(calls) == 3
    safe_error(
        evidence(client, first["edge"]["evidence_ids"][0], SUPPORT), 404, "not_found"
    )
    ingest(client, THREE, "one")
    [replacement] = issues(client)
    assert replacement["id"] not in {first["id"], second["id"]}
    assert replacement["edge"]["id"] == first["edge"]["id"]
    assert review(client, replacement, "reject").status_code == 201
    graph_view, _, _ = propose_batch(client, settings, principal)
    [edge] = [edge for edge in graph_view["edges"] if edge["id"] == first["edge"]["id"]]
    assert edge["evidence_ids"] == second["edge"]["evidence_ids"]

    citation = evidence(client, edge["evidence_ids"][0]).json()
    response = client.delete(
        f"/v1/documents/{citation['source']['document_id']}", headers=ENGINEERING
    )
    assert response.status_code == 202
    assert propose_batch(client, settings, principal) == baseline
    run_worker()
    assert len(calls) == 4


def test_same_span_review_updates_one_typed_assertion(service, ollama, monkeypatch):
    settings, client = service
    calls, answer = ollama
    answer[OWNERSHIP] = [
        candidate(OWNERSHIP, "Production Dusk", "Platform Team", relation)
        for relation in ("owned_by", "maintained_by")
    ]
    monkeypatch.setenv("AIGNITE_EDGE_PROPOSALS_ENABLED", "true")
    ingest(client, OWNERSHIP, "ownership")
    found = {issue["edge"]["relation"]: issue for issue in issues(client)}
    owner, maintainer = (found[relation] for relation in ("owned_by", "maintained_by"))
    assert owner["edge"]["evidence_ids"] == maintainer["edge"]["evidence_ids"]
    assert review(client, owner, "accept").status_code == 201
    [remaining] = issues(client)
    assert remaining["id"] == maintainer["id"]
    assert review(client, maintainer, "reject").status_code == 201
    [dusk] = entities(client, query="Dusk")["items"]
    [edge] = graph(client, dusk["id"])["edges"]
    assert edge["relation"] == "owned_by"
    assert metrics(settings)["review_counts"] == {
        "open": 0,
        "accepted": 1,
        "rejected": 1,
    }
    assert len(calls) == 1


@dataclass
class ControlledModel:
    begin: object
    end: object
    model: str = "controlled"

    def extract(self, text):
        self.begin()
        return self.end(text)


def test_model_retry_expiry_and_revocation_during_call(service):
    settings, client = service
    ingest(client, ONE, "retry")
    pin_model(settings, "controlled")
    pin_model(settings, "controlled")
    with pytest.raises(ValueError, match="Restore the original"):
        pin_model(settings, "incompatible")
    first_lease = _claim(settings, "controlled")
    assert first_lease is not None
    assert _claim(settings, "controlled") is None
    with connect(settings) as conn:
        conn.execute("UPDATE edge_proposal_jobs SET lease_until = clock_timestamp()")
    failed = ControlledModel(lambda: None, lambda _: ModelResult(None))
    assert process_one(settings, failed)
    with connect(settings) as conn:
        conn.execute("UPDATE edge_proposal_jobs SET ready_at = clock_timestamp()")
    [job] = metrics(settings)["jobs"]
    assert job["attempts"] == 2
    assert job["state"] == "pending"
    assert len(job["calls"]) == 1
    assert job["expired_or_interrupted_claims"] == 1
    assert job["reported_usage_calls"] == 0
    assert job["unreported_usage_calls"] == 1

    def revoke():
        with connect(settings) as conn:
            conn.execute("DELETE FROM document_grants")

    valid = ControlledModel(
        revoke, lambda _: ModelResult([Candidate(**candidate(ONE))])
    )
    assert process_one(settings, valid)
    assert not process_one(settings, valid)
    [job] = metrics(settings)["jobs"]
    assert job["state"] == "skipped"
    assert job["attempts"] == 3
    assert not issues(client)
    grant_support(settings, "retry")
    assert not process_one(settings, valid)
    with connect(settings) as conn:
        assert not conn.execute(
            "SELECT 1 FROM graph_assertions WHERE model_proposal"
        ).fetchone()
    assert UUID(job["version_id"]) == first_lease[0]


@pytest.mark.parametrize(
    ("text", "prediction"),
    [
        (ONE, candidate(ONE.replace("signing", "billing"))),
        (f"```\n{ONE}\n```", candidate(ONE)),
        (f"{ONE}\n{ONE}", candidate(ONE)),
        (f"Rejected: {ONE}", candidate(ONE)),
        (ONE, candidate(ONE, target="Production Unknown")),
        (ONE, {**candidate(ONE), "environment": "sandbox"}),
        (ONE, candidate(ONE, relation="owned_by")),
        (
            "Production Aurora operates independently of Production Pulsar.",
            candidate("Production Aurora operates independently of Production Pulsar."),
        ),
    ],
)
def test_prediction_requires_exact_unambiguous_grounding(text, prediction):
    assert validate_prediction(text, Candidate(**prediction)) is None


def test_conflicting_model_directions_are_deferred(service, ollama, monkeypatch):
    settings, client = service
    _, answers = ollama
    answers[ONE] = [
        candidate(ONE),
        candidate(ONE, "Production Pulsar", "Production Aurora"),
    ]
    monkeypatch.setenv("AIGNITE_EDGE_PROPOSALS_ENABLED", "true")
    ingest(client, ONE, "conflicting-directions")
    assert not issues(client)
    assert not entities(client, query="Aurora")["items"]
    [job] = metrics(settings)["jobs"]
    assert job["proposals"] == 2
    assert job["invalid"] == 2
    assert job["inserted"] == 0

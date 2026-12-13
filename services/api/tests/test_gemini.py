import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Barrier, Event
from unittest.mock import Mock

import pytest
from cryptography.fernet import Fernet
from test_conversations import QUESTION, SOURCE
from test_ingestion import ENGINEERING, accept, run_worker, upload, validate
from test_workspace_sessions import KEY, authorization

from p03.db import connect
from p04 import gemini

ACCOUNT = "gemini-owner"
AI = "/v1/ai"
KEY_ONE = "AQ.synthetic-key-one"
KEY_TWO = "AQ.synthetic-key-two"
KEY_THREE = "AQ.synthetic-key-three"


@pytest.fixture
def ai(service, monkeypatch):
    monkeypatch.setenv("AIGNITE_WORKSPACE_SIGNING_SECRET", KEY.decode())
    monkeypatch.setenv("AIGNITE_GEMINI_AVAILABLE", "true")
    monkeypatch.setenv("AIGNITE_GEMINI_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(gemini, "_COOLDOWNS", {})
    return service


def add(client, key, project="124", account=ACCOUNT, **overrides):
    return client.post(
        f"{AI}/keys",
        headers=authorization(account),
        json={
            "key": key,
            "label": f"Key {project}",
            "project_number": project,
            "paid_confirmed": True,
        }
        | overrides,
    )


def toggle(client, enabled):
    return client.post(
        f"{AI}/settings", headers=authorization(ACCOUNT), json={"enabled": enabled}
    )


def probe_key(client, key_id, account=ACCOUNT):
    return client.post(
        f"{AI}/keys/{key_id}/test", headers=authorization(account), json={}
    )


def select_excerpt(model, key, prompt, data, schema, timeout):
    assert model == "gemini-3.6-flash"
    if "excerpts" not in data:
        assert data == {"id": 1}
    if "accept" in schema["properties"]:
        return {"accept": True}, {}
    return {"ids": [1]}, {}


def ready(client, monkeypatch, keys=((KEY_ONE, "124"),)):
    monkeypatch.setattr(gemini, "_generate", select_excerpt)
    for key, project in keys:
        previous = client.get(f"{AI}/settings", headers=authorization(ACCOUNT)).json()
        existing = {item["id"] for item in previous["keys"]}
        response = add(client, key, project)
        assert response.status_code == 201, response.text
        [new] = [
            item["id"] for item in response.json()["keys"] if item["id"] not in existing
        ]
        assert probe_key(client, new).status_code == 200
    assert toggle(client, True).status_code == 200


def import_policy(client, text=SOURCE, account=ACCOUNT, key="policy"):
    accept(upload(client, "markdown", text.encode(), key, authorization(account)))
    run_worker()
    listing = client.get("/v1/documents", headers=authorization(account)).json()
    return next(item for item in listing["items"] if item["source_key"] == key)


def summary(client, document, account=ACCOUNT):
    return client.post(
        f"/v1/documents/{document['id']}/summary",
        headers=authorization(account),
        json={"version_id": document["active_version_id"]},
    )


def ask(client, path="/v1/questions", question=QUESTION):
    return client.post(
        path, headers=authorization(ACCOUNT), json={"question": question}
    )


def test_encrypted_keys_owner_billing_and_rotation(ai, monkeypatch):
    settings, client = ai
    monkeypatch.setattr(gemini, "_generate", select_excerpt)
    assert client.get(f"{AI}/settings", headers=ENGINEERING).status_code == 403
    assert add(client, KEY_ONE, paid_confirmed=False).status_code == 422
    assert add(client, KEY_ONE, paid_confirmed=1).status_code == 422
    assert add(client, "AIza-synthetic").status_code == 422
    response = add(client, KEY_ONE)
    assert response.status_code == 201
    validate("AiSettings", response.json())
    assert KEY_ONE not in response.text
    [key] = response.json()["keys"]
    key_id = key["id"]
    assert key["health"] == "untested"
    with connect(settings) as conn:
        [row] = conn.execute(
            "SELECT encrypted_key FROM workspace_gemini_keys"
        ).fetchall()
    assert KEY_ONE.encode() not in bytes(row["encrypted_key"])
    assert (
        gemini.Configuration.from_env().cipher.decrypt(bytes(row["encrypted_key"]))
        == KEY_ONE.encode()
    )
    assert add(client, KEY_ONE, "125").status_code == 409
    assert (
        client.get(f"{AI}/settings", headers=authorization("other")).json()["keys"]
        == []
    )
    assert probe_key(client, key_id, "other").status_code == 404
    assert (
        client.delete(f"{AI}/keys/{key_id}", headers=authorization("other")).status_code
        == 404
    )
    assert toggle(client, True).status_code == 409
    assert probe_key(client, key_id).json()["keys"][0]["health"] == "healthy"
    assert toggle(client, True).json()["enabled"]
    ready(client, monkeypatch, ((KEY_TWO, "124"),))
    result = client.delete(f"{AI}/keys/{key_id}", headers=authorization(ACCOUNT)).json()
    assert result["enabled"]
    [replacement] = result["keys"]
    assert replacement["health"] == "healthy"
    result = client.delete(
        f"{AI}/keys/{replacement['id']}", headers=authorization(ACCOUNT)
    ).json()
    assert not result["enabled"] and not result["keys"]


def test_cited_answers_followups_and_summary(ai, monkeypatch):
    _, client = ai
    document = import_policy(client)
    import_policy(client, "Private Receipt delivery window evidence.", "other")
    monkeypatch.setenv("AIGNITE_EXPERIMENT_ANSWER_MODE", "retrieval-only")
    monkeypatch.setenv("AIGNITE_EXPERIMENT_MODEL_PROVIDER", "groq")
    # Global demo experiments do not route a personal workspace's question.
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    baseline = ask(client)
    assert baseline.status_code == 200
    assert baseline.json()["answer_method"] == "rule_based"
    assert summary(client, document).status_code == 503
    ready(client, monkeypatch)

    def selected(*args):
        assert "Private Receipt" not in json.dumps(args[3])
        return select_excerpt(*args)

    monkeypatch.setattr(gemini, "_generate", selected)
    answer = ask(client).json()
    validate("QuestionResult", answer)
    assert answer["answer_method"] == "gemini" and answer["status"] == "answered"
    assert (
        answer["evidence"][0]["source"]["version_id"] == document["active_version_id"]
    )
    thread = ask(client, "/v1/conversations").json()
    follow = ask(
        client, f"/v1/conversations/{thread['id']}/turns", "What is it?"
    ).json()
    assert [turn["answer"]["answer_method"] for turn in follow["turns"]] == [
        "gemini",
        "gemini",
    ]
    body = summary(client, document).json()
    validate("DocumentSummary", body)
    [highlight] = body["highlights"]
    citation = client.get(
        f"/v1/evidence/{highlight['id']}", headers=authorization(ACCOUNT)
    )
    assert citation.json() == highlight
    assert summary(client, document, "other").status_code == 404

    def unavailable(*_args):
        raise gemini.Unavailable

    def malformed(*_args):
        return {"ids": [900]}, {}

    for generate in (malformed, unavailable):
        monkeypatch.setattr(gemini, "_generate", generate)
        assert ask(client).json()["answer_method"] == "local_fallback"
        assert summary(client, document).status_code == 503


@pytest.mark.parametrize("change", ["replace", "revoke", "disable"])
def test_summary_rechecks_versions_grants_and_consent(ai, monkeypatch, change):
    settings, client = ai
    document = import_policy(client)
    ready(client, monkeypatch)

    def select(*_args):
        if change == "replace":
            import_policy(client, SOURCE.replace("fourteen", "seven"))
        elif change == "revoke":
            with connect(settings) as conn:
                conn.execute("DELETE FROM document_grants")
        else:
            assert toggle(client, False).status_code == 200
        return {"ids": [1]}, {}

    monkeypatch.setattr(gemini, "_generate", select)
    assert (
        summary(client, document).status_code
        == {"replace": 409, "revoke": 404, "disable": 503}[change]
    )


def test_parallel_calls_use_distinct_keys_and_workspace_capacity(ai, monkeypatch):
    _, client = ai
    document = import_policy(client)
    ready(client, monkeypatch, ((KEY_ONE, "124"), (KEY_TWO, "124")))
    barrier = Barrier(3)
    resume = Event()
    seen = []

    def blocked(_model, key, *_args):
        seen.append(key)
        barrier.wait(timeout=4)
        assert resume.wait(timeout=4)
        return {"ids": [1]}, {}

    monkeypatch.setattr(gemini, "_generate", blocked)
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(summary, client, document) for _ in range(2)]
        try:
            barrier.wait(timeout=4)
            assert summary(client, document).status_code == 503
        finally:
            resume.set()
        assert [future.result().status_code for future in futures] == [200, 200]
    assert set(seen) == {KEY_ONE.encode(), KEY_TWO.encode()}


def test_quota_cools_all_keys_in_project_and_preserves_other_project(ai, monkeypatch):
    _, client = ai
    document = import_policy(client)
    ready(client, monkeypatch, ((KEY_ONE, "124"), (KEY_TWO, "124"), (KEY_THREE, "125")))
    seen = []

    def limited(_model, key, *_args):
        seen.append(key)
        if key in {KEY_ONE.encode(), KEY_TWO.encode()}:
            raise gemini.RateLimited(360)
        return {"ids": [1]}, {}

    monkeypatch.setattr(gemini, "_generate", limited)
    for _ in range(4):
        assert summary(client, document).status_code == 200
    assert seen.count(KEY_THREE.encode()) == 4
    assert len(seen) == 5


def test_provider_rest_payload_headers_and_response_parsing(monkeypatch):
    connection = Mock()
    connection.getresponse.return_value.__enter__ = lambda *_: (
        connection.getresponse.return_value
    )
    connection.getresponse.return_value.__exit__ = lambda *_: None
    response = connection.getresponse.return_value
    response.status = 200
    response.read1.side_effect = BytesIO(
        json.dumps(
            {
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {
                            "parts": [
                                {"text": "ignored", "thought": True},
                                {"text": '{"ids":[1]}'},
                            ]
                        },
                    }
                ],
                "usageMetadata": {"totalTokenCount": 20},
            }
        ).encode()
    ).read1
    https = Mock(return_value=connection)
    monkeypatch.setattr(gemini, "HTTPSConnection", https)
    assert gemini._generate(
        gemini.DEFAULT_MODEL, KEY_ONE.encode(), "Pick one", {}, gemini.ids_schema(1), 5
    ) == ({"ids": [1]}, {"totalTokenCount": 20})
    method, path, payload, headers = connection.request.call_args.args
    assert (
        method == "POST" and path == "/v1beta/models/gemini-3.6-flash:generateContent"
    )
    assert headers["x-goog-api-key"] == KEY_ONE.encode()
    assert KEY_ONE.encode() not in payload
    assert json.loads(payload)["generationConfig"][
        "responseJsonSchema"
    ] == gemini.ids_schema(1)
    response.status = 401
    with pytest.raises(gemini.InvalidKey):
        gemini._generate(
            gemini.DEFAULT_MODEL,
            KEY_ONE.encode(),
            "Pick one",
            {},
            gemini.ids_schema(1),
            5,
        )
    response.status = 400
    response.read1.side_effect = BytesIO(
        b'{"error":{"details":[{"reason":"API_KEY_INVALID"}]}}'
    ).read1
    with pytest.raises(gemini.InvalidKey):
        gemini._generate(
            gemini.DEFAULT_MODEL,
            KEY_ONE.encode(),
            "Pick one",
            {},
            gemini.ids_schema(1),
            5,
        )
    response.status = 429
    response.getheader.return_value = "127"
    with pytest.raises(gemini.RateLimited) as quota:
        gemini._generate(
            gemini.DEFAULT_MODEL,
            KEY_ONE.encode(),
            "Pick one",
            {},
            gemini.ids_schema(1),
            5,
        )
    assert quota.value.retry_after == 127
    response.status = 200
    response.read1.side_effect = TimeoutError
    with pytest.raises(gemini.Unavailable):
        gemini._generate(
            gemini.DEFAULT_MODEL,
            KEY_ONE.encode(),
            "Pick one",
            {},
            gemini.ids_schema(1),
            5,
        )


def test_rejected_key_is_replaced_then_retested_without_sending_sources(
    ai, monkeypatch
):
    _, client = ai
    document = import_policy(client)
    ready(client, monkeypatch, ((KEY_ONE, "124"), (KEY_TWO, "124")))

    def rejected(_model, _key, *_args):
        raise gemini.InvalidKey

    monkeypatch.setattr(gemini, "_generate", rejected)
    assert summary(client, document).status_code == 503
    keys = client.get(f"{AI}/settings", headers=authorization(ACCOUNT)).json()["keys"]
    assert [key["health"] for key in keys] == ["invalid", "invalid"]
    monkeypatch.setattr(gemini, "_generate", select_excerpt)
    assert probe_key(client, keys[0]["id"]).status_code == 200
    assert summary(client, document).status_code == 200


@pytest.mark.parametrize("workflow", ["ask", "summary"])
def test_retry_does_not_send_revoked_excerpt_to_another_key(ai, monkeypatch, workflow):
    settings, client = ai
    document = import_policy(client)
    ready(client, monkeypatch, ((KEY_ONE, "124"), (KEY_TWO, "124")))
    attempts = []

    def revoke(_model, key, *_args):
        attempts.append(key)
        with connect(settings) as conn:
            conn.execute("DELETE FROM document_grants")
        raise gemini.Unavailable

    monkeypatch.setattr(gemini, "_generate", revoke)
    if workflow == "summary":
        assert summary(client, document).status_code == 404
    else:
        assert ask(client).json()["status"] == "abstained"
    assert len(attempts) == 1


def test_deployment_groq_works_for_new_workspaces_and_keeps_credentials_server_side(
    ai, monkeypatch
):
    _, client = ai
    monkeypatch.setenv("AIGNITE_GROQ_AVAILABLE", "true")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-deployment-groq")
    from p04.model_questions import GroqModel

    def select(_model, _prompt, data, schema):
        assert "beacon" not in json.dumps(data)
        if "accept" in schema.model_fields:
            return schema(accept=True), {}
        return schema(ids=[1]), {}

    monkeypatch.setattr(GroqModel, "structured", select)
    document = import_policy(client)
    other = "new-groq-workspace"
    import_policy(client, "A private beacon statement.", account=other)
    for account in (ACCOUNT, other):
        response = client.get(f"{AI}/settings", headers=authorization(account))
        validate("AiSettings", response.json())
        assert response.json()["groq_available"]
        assert response.json()["keys"] == []
        assert "synthetic-deployment-groq" not in response.text
    response = ask(client).json()
    validate("QuestionResult", response)
    assert response["answer_method"] == "groq"
    assert response["status"] == "answered"
    highlights = summary(client, document).json()
    validate("DocumentSummary", highlights)
    assert highlights["provider"] == "groq"
    assert (
        highlights["highlights"][0]["source"]["version_id"]
        == document["active_version_id"]
    )
    assert summary(client, document, other).status_code == 404

    def unavailable(*_args):
        from p03.intake import IntakeError

        raise IntakeError(503)

    monkeypatch.setattr(GroqModel, "structured", unavailable)
    assert ask(client).json()["answer_method"] == "local_fallback"
    assert summary(client, document).status_code == 503
    ready(client, monkeypatch)
    assert ask(client).json()["answer_method"] == "gemini"
    assert summary(client, document).json()["provider"] == "gemini"


def test_deployment_groq_applies_to_authenticated_shared_workspace(ai, monkeypatch):
    _, client = ai
    monkeypatch.setenv("AIGNITE_GROQ_AVAILABLE", "true")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-deployment-groq")
    assert client.get(f"{AI}/settings").status_code == 401
    assert client.get(f"{AI}/settings", headers=ENGINEERING).json() == {
        "available": False,
        "enabled": False,
        "keys": [],
        "groq_available": True,
        "gemini_deployment_available": False,
    }
    assert (
        client.post(
            f"{AI}/settings", headers=ENGINEERING, json={"enabled": True}
        ).status_code
        == 403
    )


def test_deployment_gemini_handles_groq_quota_for_all_workspaces(ai, monkeypatch):
    _, client = ai
    monkeypatch.setenv("AIGNITE_GROQ_AVAILABLE", "true")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-deployment-groq")
    monkeypatch.setenv("AIGNITE_GEMINI_DEPLOYMENT_PAID_CONFIRMED", "true")
    monkeypatch.setenv("GEMINI_API_KEY1", KEY_ONE)
    monkeypatch.setenv("GEMINI_API_KEY2", KEY_TWO)
    from p04.model_questions import GroqModel

    document = import_policy(client)
    second_account = "another-deployment-workspace"
    second_document = import_policy(client, account=second_account)
    groq_calls = []
    gemini_keys = []

    def rate_limited(_model, *_args):
        groq_calls.append(True)
        raise gemini.RateLimited(60)

    def select(model, key, *args):
        gemini_keys.append(key)
        return select_excerpt(model, key, *args)

    monkeypatch.setattr(GroqModel, "structured", rate_limited)
    monkeypatch.setattr(gemini, "_generate", select)
    assert client.get(f"{AI}/settings", headers=authorization(ACCOUNT)).json()[
        "gemini_deployment_available"
    ]
    assert ask(client).json()["answer_method"] == "gemini"
    assert (
        summary(client, second_document, second_account).json()["provider"] == "gemini"
    )
    assert summary(client, document, second_account).status_code == 404
    assert len(groq_calls) == 1
    assert set(gemini_keys) == {KEY_ONE.encode(), KEY_TWO.encode()}

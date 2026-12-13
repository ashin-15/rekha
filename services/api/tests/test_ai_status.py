from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_ingestion import ENGINEERING, validate

import main
from p03.config import Principal, Settings


def test_status_routes_and_semantic_readiness(monkeypatch):
    settings = Settings(database_url="", source_storage=Path("/tmp"))
    principal = Principal("engineering")
    monkeypatch.setattr(main.Settings, "from_env", lambda: settings)
    monkeypatch.setattr(main, "session", lambda *_: principal)
    monkeypatch.setattr(main.GroqModel, "for_workspace", lambda: None)
    monkeypatch.setattr(main.gemini.Pool, "for_workspace", lambda *_: None)
    monkeypatch.setattr(main.LocalModel, "from_env", lambda: None)
    assert main.get_ai_status(None) == {
        "answer_route": "rule_based",
        "semantic_search": "not_configured",
    }

    monkeypatch.setattr(
        main.LocalModel,
        "from_env",
        lambda: main.LocalModel("retrieval-only", "test", 11434),
    )
    monkeypatch.setattr(
        main.Settings,
        "from_env",
        lambda: Settings(
            database_url="", source_storage=Path("/tmp"), embedding_model_path="/model"
        ),
    )
    monkeypatch.setattr(main, "connect", lambda _: nullcontext(Mock()))
    monkeypatch.setattr(main, "storage_ready", lambda _: True)
    monkeypatch.setattr(main.embeddings, "get_embedder", lambda _: object())
    assert main.get_ai_status(None) == {
        "answer_route": "ollama",
        "semantic_search": "ready",
    }
    monkeypatch.setattr(main.embeddings, "get_embedder", lambda _: None)
    assert main.get_ai_status(None)["semantic_search"] == "unavailable"
    monkeypatch.setattr(main.gemini.Pool, "for_workspace", lambda *_: object())
    assert main.get_ai_status(None)["answer_route"] == "gemini"
    monkeypatch.setattr(main.GroqModel, "for_workspace", lambda: object())
    assert main.get_ai_status(None)["answer_route"] == "groq"


def test_personal_workspace_does_not_use_experimental_model(monkeypatch):
    settings = Settings(database_url="", source_storage=Path("/tmp"))
    principal = Principal(
        "account-example", workspace="account-example", can_ingest=True
    )
    monkeypatch.setattr(main.Settings, "from_env", lambda: settings)
    monkeypatch.setattr(main, "session", lambda *_: principal)
    monkeypatch.setattr(main.GroqModel, "for_workspace", lambda: None)
    monkeypatch.setattr(main.gemini.Pool, "for_workspace", lambda *_: None)
    monkeypatch.setattr(
        main.LocalModel,
        "from_env",
        lambda: pytest.fail("unexpected experimental route"),
    )
    assert main.get_ai_status(None)["answer_route"] == "rule_based"


def test_model_labels_exclude_preflight_abstentions():
    assert main.label_model_answer(
        {"status": "abstained", "_model_not_invoked": True}, "ollama"
    ) == {"status": "abstained"}
    assert (
        main.label_model_answer({"status": "answered"}, "ollama")["answer_method"]
        == "ollama"
    )


def test_status_and_answer_through_authenticated_api(service, monkeypatch):
    _, client = service
    for name in (
        "AIGNITE_GROQ_AVAILABLE",
        "AIGNITE_GEMINI_AVAILABLE",
        "AIGNITE_EXPERIMENT_ANSWER_MODE",
    ):
        monkeypatch.delenv(name, raising=False)
    assert client.get("/v1/ai/status").status_code == 401
    response = client.get("/v1/ai/status", headers=ENGINEERING)
    assert response.status_code == 200
    assert response.json() == {
        "answer_route": "rule_based",
        "semantic_search": "not_configured",
    }
    validate("AiStatus", response.json())
    answer = client.post(
        "/v1/questions",
        headers=ENGINEERING,
        json={"question": "What depends on checkout?"},
    )
    assert answer.status_code == 200
    assert answer.json()["answer_method"] == "rule_based"

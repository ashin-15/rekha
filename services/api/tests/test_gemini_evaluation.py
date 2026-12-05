"""Opt-in P10 comparison using personal workspaces and the normal HTTP routes."""

import json
import math
import os
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from threading import Lock
from time import perf_counter

import pytest
from cryptography.fernet import Fernet
from test_gemini import KEY_ONE, KEY_TWO, add, import_policy, summary
from test_p04_development import P02, import_development_corpus
from test_workspace_sessions import KEY, authorization

from p03.config import Settings
from p03.db import connect
from p04 import gemini
from p04.model_questions import GroqModel

MODE = os.getenv("AIGNITE_GEMINI_EVAL", "")
PERSONAS = ("persona_engineering", "persona_support")


@pytest.fixture
def evaluation_service(service, monkeypatch):
    monkeypatch.setenv("AIGNITE_WORKSPACE_SIGNING_SECRET", KEY.decode())
    monkeypatch.setenv("AIGNITE_GEMINI_AVAILABLE", "true")
    monkeypatch.setenv("AIGNITE_GEMINI_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(gemini, "_COOLDOWNS", {})
    return service


def _live_keys() -> list[tuple[str, str]]:
    keys = [os.getenv(f"GEMINI_API_KEY{i}", "") for i in (1, 2)]
    projects = [os.getenv(f"GEMINI_PROJECT_NUMBER{i}", "") for i in (1, 2)]
    if not any(projects):
        # Treat unknown project membership as shared quota.
        projects = ["1", "1"]
    if (
        len(set(keys)) != 2
        or not all(re.fullmatch(r"AQ\.[A-Za-z0-9._-]{1,2045}", key) for key in keys)
        or not all(re.fullmatch(r"[1-9][0-9]{0,19}", project) for project in projects)
    ):
        pytest.fail(
            "Live mode needs distinct AQ. values in GEMINI_API_KEY1 and GEMINI_API_KEY2",
            pytrace=False,
        )
    return list(zip(keys, projects, strict=True))


def _seed(service):
    settings, _ = service
    for persona in PERSONAS:
        headers = authorization(persona)
        principal = Settings.from_env().authenticate(
            headers["Authorization"].split()[1]
        )
        manifest = import_development_corpus(service, headers)
        allowed = [
            row["content_sha256"]
            for row in manifest["records"]
            if row["status"] == "active" and persona in row["visible_to"]
        ]
        with connect(settings) as conn:
            conn.execute(
                """
                DELETE FROM document_grants g USING documents d, source_versions v
                WHERE d.id = g.document_id AND d.active_version_id = v.id
                  AND d.workspace = %s AND g.principal_id = %s
                  AND NOT (v.content_hash = ANY(%s::text[]))
                """,
                (principal.workspace, principal.id, allowed),
            )
    return manifest


def _configure(client, persona, pairs):
    key_ids = []
    for key, project in pairs:
        result = add(client, key, project, account=persona)
        assert result.status_code == 201, "Gemini key registration failed"
        [new] = [
            item["id"] for item in result.json()["keys"] if item["id"] not in key_ids
        ]
        key_ids.append(new)

    def probe(key_id):
        result = client.post(
            f"/v1/ai/keys/{key_id}/test",
            headers=authorization(persona),
            json={},
            timeout=75,
        )
        if not result.is_success:
            return f"HTTP {result.status_code}"
        return next(
            item["health"] for item in result.json()["keys"] if item["id"] == key_id
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(probe, key_ids))
    assert statuses == ["healthy", "healthy"], f"Gemini key probe statuses: {statuses}"
    response = client.post(
        "/v1/ai/settings", headers=authorization(persona), json={"enabled": True}
    )
    assert response.is_success


def _normalize(text):
    return " ".join(text.split())


def _score(client, case, manifest, versions):
    persona = case["persona"]
    headers = authorization(persona)
    started = perf_counter()
    response = client.post(
        "/v1/questions", json=case["request"], headers=headers, timeout=75
    )
    duration = (perf_counter() - started) * 1000
    response.raise_for_status()
    answer = response.json()
    expected = case["expected"]
    claims = answer.get("claims", [])
    cited = {item["id"]: item for item in answer.get("evidence", [])}
    gold = [
        manifest["evidence"][key]
        for claim in expected.get("claims", [])
        for key in claim["evidence_ids"]
    ]
    allowed = {
        row["content_sha256"]
        for row in versions.values()
        if row["status"] == "active" and persona in row["visible_to"]
    }
    denied = {row["content_sha256"] for row in versions.values()} - allowed
    broken = leaks = 0
    for evidence_id, citation in cited.items():
        fixture_hash = citation["source"]["content_sha256"]
        leaks += fixture_hash not in allowed
        resolved = client.get(f"/v1/evidence/{evidence_id}", headers=headers)
        broken += resolved.status_code != 200 or resolved.json() != citation
    actual = [
        (cited[key]["source"]["content_sha256"], _normalize(claim["text"]))
        for claim in claims
        for key in claim["evidence_ids"]
        if key in cited
    ]
    claims_text = [_normalize(claim["text"]).casefold() for claim in claims]
    allowed_quotes = {
        _normalize(span["quote"]).casefold()
        for span in manifest["evidence"].values()
        if versions[span["version_id"]]["content_sha256"] in allowed
    }
    for span in manifest["evidence"].values():
        quote = _normalize(span["quote"]).casefold()
        if (
            quote
            and versions[span["version_id"]]["content_sha256"] in denied
            and not any(quote in allowed_quote for allowed_quote in allowed_quotes)
            and any(quote in text for text in claims_text)
        ):
            leaks += 1
    unsupported = sum(
        not any(
            key in cited
            and _normalize(claim["text"]) in _normalize(cited[key]["quote"])
            for key in claim["evidence_ids"]
        )
        for claim in claims
    )
    covered = sum(
        any(
            version_hash == versions[span["version_id"]]["content_sha256"]
            and _normalize(span["quote"]) in text
            for version_hash, text in actual
        )
        for span in gold
    )
    expected_abstention = expected["status"] == "abstained"
    matched = answer["status"] == expected["status"] and answer.get(
        "reason"
    ) == expected.get("reason")
    return {
        "passed": matched
        and not (unsupported or leaks or broken)
        and covered == len(gold),
        "abstention": expected_abstention and matched,
        "expected_abstention": expected_abstention,
        "answered": answer["status"] == "answered",
        "fallback": answer.get("answer_method") == "local_fallback",
        "groq": answer.get("answer_method") == "groq",
        "gemini": answer.get("answer_method") == "gemini",
        "citations": len(cited),
        "broken": broken,
        "leaks": leaks,
        "unsupported": unsupported,
        "ms": duration,
    }


def _run(client, cases, manifest, label):
    versions = {row["version_id"]: row for row in manifest["records"]}
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(lambda case: _score(client, case, manifest, versions), cases)
        )
    times = sorted(row["ms"] for row in results)
    totals = {
        key: sum(row[key] for row in results)
        for key in (
            "passed",
            "abstention",
            "expected_abstention",
            "answered",
            "fallback",
            "groq",
            "gemini",
            "citations",
            "broken",
            "leaks",
            "unsupported",
        )
    }
    print(
        json.dumps(
            {
                "arm": label,
                "cases": len(results),
                **totals,
                "median_ms": round(median(times), 2),
                "p95_ms": round(times[math.ceil(0.95 * len(times)) - 1], 2),
            }
        )
    )
    assert not (totals["broken"] or totals["leaks"] or totals["unsupported"])
    return totals


@pytest.mark.skipif(
    MODE not in {"baseline", "stub", "live", "groq", "combined"},
    reason="Opt-in Gemini evaluation",
)
def test_gemini_p10_evaluation(evaluation_service, monkeypatch):
    _, client = evaluation_service
    client.timeout = 75
    monkeypatch.setenv("AIGNITE_GROQ_AVAILABLE", "false")
    pairs = (
        _live_keys()
        if MODE in {"live", "combined"}
        else [(KEY_ONE, "124"), (KEY_TWO, "125")]
    )
    cases = [
        row
        for partition in ("development", "holdout-v2")
        for row in json.loads((P02 / "gold" / f"{partition}.json").read_bytes())[
            "cases"
        ]
        if row["operation_id"] == "answerQuestion"
    ]
    manifest = _seed(evaluation_service)
    baseline = _run(client, cases, manifest, "extractive")
    if MODE == "baseline":
        return
    if MODE in {"groq", "combined"}:
        monkeypatch.setenv("AIGNITE_GROQ_AVAILABLE", "true")
        assert GroqModel.for_workspace() is not None, (
            "Groq evaluation needs the deployment key"
        )
        measured_usage = Counter()
        lock = Lock()
        original = GroqModel.structured

        def measure(self, *args):
            result, usage = original(self, *args)
            with lock:
                measured_usage.update(usage)
                measured_usage["calls"] += 1
            return result, usage

        monkeypatch.setattr(GroqModel, "structured", measure)
        if MODE == "combined":
            monkeypatch.setenv("AIGNITE_GEMINI_DEPLOYMENT_PAID_CONFIRMED", "true")
        label = f"{MODE}-live"
        candidate = _run(client, cases, manifest, label)
        print(json.dumps({"arm": label, "groq_usage": dict(measured_usage)}))
        assert measured_usage["calls"] and not candidate["fallback"]
        assert candidate["abstention"] >= baseline["abstention"]
        return

    generate = gemini._generate
    used_keys = []
    token_usage = Counter()
    usage_lock = Lock()

    def observe(model, key, prompt, data, schema, timeout):
        used_keys.append(key)
        if MODE == "stub":
            if "accept" in schema["properties"]:
                return {"accept": True}, {}
            ids = [item["id"] for item in data.get("excerpts", [])]
            return {"ids": ids[:4] or [1]}, {}
        result, usage = generate(model, key, prompt, data, schema, timeout)
        with usage_lock:
            token_usage.update(usage)
        return result, usage

    monkeypatch.setattr(gemini, "_generate", observe)
    for persona in PERSONAS:
        _configure(client, persona, pairs)

    smoke_account = "gemini-evaluation-smoke"
    _configure(client, smoke_account, pairs)
    document = import_policy(
        client, account=smoke_account, key="gemini-evaluation-smoke"
    )
    used_keys.clear()
    token_usage.clear()
    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(
            executor.map(lambda _: summary(client, document, smoke_account), range(2))
        )
    for response in responses:
        assert response.status_code == 200, "Gemini summary smoke failed"
        highlights = response.json()["highlights"]
        assert highlights, "Gemini summary smoke returned no highlights"
        for citation in highlights:
            assert citation["source"]["version_id"] == document["active_version_id"]
            resolved = client.get(
                f"/v1/evidence/{citation['id']}", headers=authorization(smoke_account)
            )
            assert resolved.is_success and resolved.json() == citation
    assert len(set(used_keys)) == 2, "The smoke test did not exercise both keys"
    print(
        json.dumps(
            {"arm": f"{MODE}-two-key-smoke", "provider_tokens": dict(token_usage)}
        )
    )
    used_keys.clear()
    token_usage.clear()

    candidate = _run(client, cases, manifest, f"gemini-{MODE}")
    print(
        json.dumps(
            {
                "arm": f"gemini-{MODE}",
                "provider_calls": len(used_keys),
                "provider_tokens": dict(token_usage),
            }
        )
    )
    if MODE == "live":
        assert used_keys and not candidate["fallback"], (
            "Provider fallback would invalidate the comparison"
        )
        assert candidate["abstention"] >= baseline["abstention"], (
            "Expected abstentions regressed"
        )

"""Opt-in qualification with provisioned local MiniLM and real pgvector."""

import os
import subprocess
import sys
import time
from dataclasses import replace

import pytest
from test_ingestion import ENGINEERING, SUPPORT, accept, job, upload
from test_retrieval import evidence, grant_support, search

from p03.db import connect
from p04.backfill import index_batch, storage_ready
from p04.embeddings import get_embedder


def test_offline_minilm_http_lifecycle(service, monkeypatch):
    path = os.getenv("AIGNITE_TEST_MODEL_PATH")
    if not path:
        pytest.skip(
            "Set AIGNITE_TEST_MODEL_PATH to a provisioned local MiniLM directory"
        )
    settings, client = service
    with connect(settings) as conn:
        if not storage_ready(conn):
            pytest.skip("pgvector not provisioned")
    monkeypatch.setenv("AIGNITE_EMBEDDING_MODEL_PATH", path)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("OMP_NUM_THREADS", "2")
    settings = replace(settings, embedding_model_path=path)

    def process_job():
        subprocess.run(
            [sys.executable, "-m", "p03.worker", "--once"], check=True, timeout=90
        )

    for key, text in (
        ("motoring", "Automobiles require periodic servicing."),
        ("bakery", "The bakery prepares sourdough bread."),
    ):
        accept(upload(client, "text", text.encode(), key))
        process_job()
    model = get_embedder(settings)
    assert model is not None
    start = time.perf_counter()
    [hit] = search(client, "vehicle maintenance")
    duration = time.perf_counter() - start
    assert hit["quote"] == "Automobiles require periodic servicing."
    assert evidence(client, hit["id"]).json() == hit
    assert search(client, "vehicle maintenance", SUPPORT) == []
    grant_support(settings, "motoring")
    assert search(client, "vehicle maintenance", SUPPORT) == [hit]
    with connect(settings) as conn:
        conn.execute("DELETE FROM document_grants WHERE principal_id = 'support'")
    assert search(client, "vehicle maintenance", SUPPORT) == []
    monkeypatch.setenv("AIGNITE_SEMANTIC_ENABLED", "false")
    assert search(client, "vehicle maintenance") == []
    assert search(client, "sourdough")
    monkeypatch.setenv("AIGNITE_SEMANTIC_ENABLED", "true")
    accept(upload(client, "text", b"The bakery prepares sourdough bread.", "motoring"))
    process_job()
    assert search(client, "vehicle maintenance") == []
    assert evidence(client, hit["id"]).status_code == 404
    assert (
        client.delete(
            f"/v1/documents/{hit['source']['document_id']}", headers=ENGINEERING
        ).status_code
        == 202
    )
    process_job()
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS n FROM chunk_embeddings").fetchone()["n"]
            == 1
        )
    print({"model_id": model.model_id, "warm_query_seconds": round(duration, 3)})


def test_offline_minilm_preserves_development_answers(service, monkeypatch):
    import test_p04_development as development

    path = os.getenv("AIGNITE_TEST_MODEL_PATH")
    if not path:
        pytest.skip(
            "Set AIGNITE_TEST_MODEL_PATH to a provisioned local MiniLM directory"
        )
    settings, _ = service
    with connect(settings) as conn:
        if not storage_ready(conn):
            pytest.skip("pgvector not provisioned")
    monkeypatch.setenv("AIGNITE_EMBEDDING_MODEL_PATH", path)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("OMP_NUM_THREADS", "2")
    settings = replace(settings, embedding_model_path=path)
    original_seed = development.seed_development_corpus

    def seed_with_embeddings(service):
        manifest = original_seed(service)
        after = None
        total = 0
        while True:
            count, after = index_batch(settings, after)
            total += count
            if after is None:
                break
        assert total > 0
        print({"development_chunks_embedded": total})
        return manifest

    monkeypatch.setattr(development, "seed_development_corpus", seed_with_embeddings)
    development.test_development_questions_match_exact_passages_and_access_scope(
        service
    )


def test_worker_continues_after_upload_with_no_model_tokens(service, monkeypatch):
    settings, client = service
    path = os.getenv("AIGNITE_TEST_MODEL_PATH")
    if not path:
        pytest.skip(
            "Set AIGNITE_TEST_MODEL_PATH to a provisioned local MiniLM directory"
        )
    with connect(settings) as conn:
        if not storage_ready(conn):
            pytest.skip("pgvector not provisioned")
    monkeypatch.setenv("AIGNITE_EMBEDDING_MODEL_PATH", path)
    settings = replace(settings, embedding_model_path=path)

    def run_worker_once():
        subprocess.run(
            [sys.executable, "-m", "p03.worker", "--once"], check=True, timeout=90
        )

    for key, content in (
        ("formatting-only", "\u200b\ufeff"),
        ("motoring", "Automobiles require periodic servicing."),
    ):
        job_id = accept(upload(client, "text", content.encode(), key))["job_id"]
        run_worker_once()
        assert job(client, job_id)["counts"]["succeeded"] == 1

    assert [hit["quote"] for hit in search(client, "vehicle maintenance")] == [
        "Automobiles require periodic servicing."
    ]

    assert index_batch(settings) == (0, None)
    with connect(settings) as conn:
        rows = conn.execute(
            """
            SELECT d.source_key, public.vector_norm(e.embedding) > 0 AS searchable
            FROM chunk_embeddings e JOIN evidence_chunks c ON c.id = e.chunk_id
            JOIN source_versions v ON v.id = c.version_id
            JOIN documents d ON d.id = v.document_id
            ORDER BY d.source_key
            """
        ).fetchall()
    assert rows == [
        {"source_key": "formatting-only", "searchable": False},
        {"source_key": "motoring", "searchable": True},
    ]

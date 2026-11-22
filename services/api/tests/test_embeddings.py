from dataclasses import replace
from pathlib import Path
from threading import Lock
from types import SimpleNamespace

import pytest
from test_ingestion import ENGINEERING
from test_retrieval import ingest

from p03 import deletion
from p03.db import connect
from p04 import backfill, embeddings


def test_empty_token_inputs_do_not_block_other_embeddings():
    calls = []

    class Tokenizer:
        def encode(self, text, add_special_tokens):
            return [1] if text == "valid" else []

        def decode(self, tokens):
            return "valid"

    def encode(windows, **kwargs):
        calls.append(windows)
        return [[1.0] + [0.0] * (embeddings.DIMENSIONS - 1) for _ in windows]

    model = embeddings.LocalEmbeddings.__new__(embeddings.LocalEmbeddings)
    model.lock = Lock()
    model.model = SimpleNamespace(
        max_seq_length=256, tokenizer=Tokenizer(), encode=encode
    )
    assert model.encode(["\u200b", "\ufeff"], 2) == [None, None]
    assert calls == []
    result = model.encode(["\u200b", "valid", "\ufeff"], 3)
    assert result == [None, [1.0] + [0.0] * (embeddings.DIMENSIONS - 1), None]
    assert calls == [["valid"]]


def test_backfill_retry_batching_and_model_change(vector_service):
    settings, client, fake = vector_service
    for index in range(3):
        ingest(client, f"Synthetic storage document number {index}.", f"doc-{index}")
    settings = replace(settings, embedding_batch_size=2)
    assert backfill.index_batch(settings)[0] == 2
    assert backfill.index_batch(settings)[0] == 1
    assert backfill.index_batch(settings) == (0, None)
    fake.model_id = "synthetic-model-b"
    assert backfill.index_batch(settings)[0] == 2
    assert backfill.index_batch(settings)[0] == 1
    with connect(settings) as conn:
        rows = conn.execute("SELECT DISTINCT model_id FROM chunk_embeddings").fetchall()
        assert rows == [{"model_id": "synthetic-model-b"}]


def test_inference_failure_leaves_retryable_chunks(vector_service, monkeypatch):
    settings, client, fake = vector_service
    ingest(client, "Synthetic retryable embedding passage.", "retry")
    original = fake.encode

    def fail(*args):
        raise RuntimeError("Synthetic model unavailable")

    monkeypatch.setattr(fake, "encode", fail)
    with pytest.raises(RuntimeError):
        backfill.index_batch(settings)
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS n FROM chunk_embeddings").fetchone()["n"]
            == 0
        )
        assert (
            conn.execute(
                "SELECT count(*) AS n FROM source_versions WHERE indexed_at IS NOT NULL"
            ).fetchone()["n"]
            == 1
        )
    monkeypatch.setattr(fake, "encode", original)
    assert backfill.index_batch(settings)[0] == 1


def test_replacement_during_inference_does_not_save_old_vectors(
    vector_service, monkeypatch
):
    settings, client, fake = vector_service
    ingest(client, "Synthetic original source passage.", "replace")
    original = fake.encode

    def replace_source(texts, batch_size):
        ingest(client, "Synthetic replacement source passage.", "replace")
        return original(texts, batch_size)

    with monkeypatch.context() as patch:
        patch.setattr(fake, "encode", replace_source)
        assert backfill.index_batch(settings)[0] == 0
    assert backfill.index_batch(settings)[0] == 1
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS n FROM chunk_embeddings").fetchone()["n"]
            == 1
        )


def test_tombstone_during_inference_and_cleanup(vector_service, monkeypatch):
    settings, client, fake = vector_service
    ingest(client, "Synthetic deleted source passage.", "delete")
    with connect(settings) as conn:
        document = conn.execute("SELECT id FROM documents").fetchone()["id"]
    original = fake.encode

    def remove_source(texts, batch_size):
        response = client.delete(f"/v1/documents/{document}", headers=ENGINEERING)
        assert response.status_code == 202
        return original(texts, batch_size)

    monkeypatch.setattr(fake, "encode", remove_source)
    assert backfill.index_batch(settings)[0] == 0
    deletion.process_deletion(settings, deletion.claim_deletion(settings))
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS n FROM chunk_embeddings").fetchone()["n"]
            == 0
        )


def test_local_model_unavailable_and_disabled():
    # No imports or remote calls are needed for lexical-only installations.
    from p03.config import Settings

    settings = Settings(database_url="", source_storage=Path("/tmp"))
    assert embeddings.get_embedder(settings) is None
    assert (
        embeddings.get_embedder(
            replace(settings, semantic_enabled=False, embedding_model_path="/missing")
        )
        is None
    )
    assert (
        embeddings.get_embedder(replace(settings, embedding_model_path="/missing"))
        is None
    )


@pytest.mark.parametrize("vector", [[0.0] * 384, [float("nan")] * 384, [1.0, 2.0]])
def test_invalid_model_outputs_are_rejected(vector):
    with pytest.raises(ValueError):
        embeddings.vector_literal(vector)

from dataclasses import replace

import psycopg
import pytest
from test_retrieval import ingest

from p03.config import Settings
from p03.db import connect, migrate


def test_semantic_config_is_explicit_and_validated(monkeypatch):
    monkeypatch.delenv("AIGNITE_SEMANTIC_ENABLED", raising=False)
    assert Settings.from_env().semantic_enabled
    monkeypatch.setenv("AIGNITE_SEMANTIC_ENABLED", "false")
    assert not Settings.from_env().semantic_enabled
    monkeypatch.setenv("AIGNITE_SEMANTIC_ENABLED", "sometimes")
    with pytest.raises(ValueError):
        Settings.from_env()
    monkeypatch.setenv("AIGNITE_SEMANTIC_ENABLED", "true")
    with pytest.raises(ValueError):
        replace(Settings.from_env(), embedding_batch_size=0)


def test_optional_vector_migration_is_repeatable(service):
    settings, _ = service
    migrate(settings)
    migrate(settings)
    with connect(settings) as conn:
        available = conn.execute(
            "SELECT to_regtype('public.vector') IS NOT NULL AS ready"
        ).fetchone()["ready"]
        applied = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version = '006_embeddings'"
        ).fetchone()
        assert bool(applied) == available
        assert (
            bool(
                conn.execute(
                    "SELECT to_regclass('chunk_embeddings') AS name"
                ).fetchone()["name"]
            )
            == available
        )


def test_vector_dimensions_and_chunk_cleanup(service):
    settings, client = service
    with connect(settings) as conn:
        if not conn.execute(
            "SELECT to_regclass('chunk_embeddings') AS name"
        ).fetchone()["name"]:
            pytest.skip("pgvector not provisioned")
    ingest(client, "Synthetic storage validation passage.", "storage")
    with connect(settings) as conn:
        chunk = conn.execute(
            "SELECT id FROM evidence_chunks WHERE searchable"
        ).fetchone()["id"]
        with pytest.raises(psycopg.DataError), conn.transaction():
            conn.execute(
                "INSERT INTO chunk_embeddings VALUES (%s, 'test', '[1,2]', now())",
                (chunk,),
            )
        conn.execute(
            "INSERT INTO chunk_embeddings (chunk_id, model_id, embedding) VALUES (%s, 'test', %s::public.vector)",
            (chunk, str([1.0] + [0.0] * 383)),
        )
        conn.execute("DELETE FROM evidence_chunks WHERE id = %s", (chunk,))
        assert (
            conn.execute("SELECT count(*) AS n FROM chunk_embeddings").fetchone()["n"]
            == 0
        )

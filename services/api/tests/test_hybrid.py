from uuid import UUID

from test_ingestion import ENGINEERING, SUPPORT, run_worker
from test_retrieval import evidence, grant_support, ingest, search

from p03.db import connect
from p04 import backfill
from p04 import evidence as retrieval
from p04.fusion import reciprocal_rank_fusion


def semantic_fixture(vector_service, monkeypatch):
    settings, client, fake = vector_service

    def encode(texts, batch_size):
        results = []
        for text in texts:
            axis = (
                0
                if any(term in text.lower() for term in ("automobile", "vehicle"))
                else 1
            )
            results.append([float(index == axis) for index in range(384)])
        return results

    monkeypatch.setattr(fake, "encode", encode)
    ingest(client, "Automobiles require periodic servicing.", "motoring")
    ingest(client, "The bakery prepares sourdough bread.", "bakery")
    assert backfill.index_batch(settings)[0] == 2
    return settings, client, fake


def test_rrf_promotes_agreement_and_ignores_duplicates():
    a, b, c = [UUID(int=i) for i in range(1, 4)]
    assert reciprocal_rank_fusion([[a, b, b], [b, c]], 3) == [b, a, c]
    assert reciprocal_rank_fusion([[a], [b]], 1) == [a]


def test_semantic_match_returns_exact_citation_with_permissions(
    vector_service, monkeypatch
):
    settings, client, _ = semantic_fixture(vector_service, monkeypatch)
    [hit] = search(client, "vehicle maintenance")
    assert hit["quote"] == "Automobiles require periodic servicing."
    assert evidence(client, hit["id"]).json() == hit
    assert search(client, "vehicle maintenance", SUPPORT) == []
    grant_support(settings, "motoring")
    assert search(client, "vehicle maintenance", SUPPORT) == [hit]
    with connect(settings) as conn:
        conn.execute(
            "UPDATE documents SET workspace = 'other' WHERE source_key = 'motoring'"
        )
    assert search(client, "vehicle maintenance", SUPPORT) == []


def test_disabled_failed_and_incompatible_models_fall_back(vector_service, monkeypatch):
    settings, client, fake = semantic_fixture(vector_service, monkeypatch)
    monkeypatch.setenv("AIGNITE_SEMANTIC_ENABLED", "false")
    assert search(client, "vehicle maintenance") == []
    [lexical] = search(client, "sourdough")
    monkeypatch.setenv("AIGNITE_SEMANTIC_ENABLED", "true")
    fake.model_id = "incompatible-model"
    assert search(client, "vehicle maintenance") == []
    assert search(client, "sourdough") == [lexical]

    def fail(*args):
        raise RuntimeError("Synthetic model outage")

    monkeypatch.setattr(fake, "encode", fail)
    assert search(client, "sourdough") == [lexical]
    with connect(settings) as conn:
        conn.execute("DROP TABLE chunk_embeddings")
    assert search(client, "sourdough") == [lexical]


def test_grant_revocation_after_vector_ranking_hides_citation(
    vector_service, monkeypatch
):
    settings, client, _ = semantic_fixture(vector_service, monkeypatch)
    grant_support(settings, "motoring")
    original = retrieval.semantic_ids

    def revoke(*args, **kwargs):
        ids = original(*args, **kwargs)
        assert ids
        with connect(settings) as conn:
            conn.execute("DELETE FROM document_grants WHERE principal_id = 'support'")
        return ids

    monkeypatch.setattr(retrieval, "semantic_ids", revoke)
    assert (
        search(client, "vehicle maintenance", SUPPORT, origin="markdown_upload") == []
    )


def test_stale_vectors_are_hidden_on_replacement_and_deletion(
    vector_service, monkeypatch
):
    settings, client, _ = semantic_fixture(vector_service, monkeypatch)
    [old] = search(client, "vehicle maintenance")
    ingest(client, "The bakery has taken over this handbook.", "motoring")
    assert search(client, "vehicle maintenance") == []
    assert evidence(client, old["id"]).status_code == 404
    assert backfill.index_batch(settings)[0] == 1
    assert search(client, "vehicle maintenance") == []
    document = old["source"]["document_id"]
    assert (
        client.delete(f"/v1/documents/{document}", headers=ENGINEERING).status_code
        == 202
    )
    run_worker()
    with connect(settings) as conn:
        assert (
            conn.execute("SELECT count(*) AS n FROM chunk_embeddings").fetchone()["n"]
            == 1
        )

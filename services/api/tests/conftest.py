import os
import socket
import time
from dataclasses import replace
from pathlib import Path
from threading import Thread
from uuid import uuid4

import httpx
import psycopg
import pytest
import uvicorn
from psycopg import sql
from psycopg.conninfo import make_conninfo

from main import app
from p03.config import Settings
from p03.db import connect, migrate
from p04 import backfill, embeddings


@pytest.fixture
def service(tmp_path, monkeypatch, request):
    base_url = os.environ.get("AIGNITE_TEST_DATABASE_URL")
    if not base_url:
        pytest.skip("Set AIGNITE_TEST_DATABASE_URL to a disposable PostgreSQL database")
    schema_name = f"p03_{uuid4().hex}"
    schema = sql.Identifier(schema_name)
    with psycopg.connect(base_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        try:
            monkeypatch.setenv(
                "DATABASE_URL",
                make_conninfo(base_url, options=f"-csearch_path={schema_name}"),
            )
            monkeypatch.setenv("SOURCE_STORAGE_DIR", str(tmp_path / "uploads"))
            monkeypatch.setenv("AIGNITE_EMBEDDING_MODEL_PATH", "")
            monkeypatch.setenv("AIGNITE_SEMANTIC_ENABLED", "true")
            monkeypatch.setenv(
                "AIGNITE_ENGINEERING_CREDENTIAL",
                "p03-synthetic-engineering",
            )
            monkeypatch.setenv("AIGNITE_SUPPORT_CREDENTIAL", "p03-synthetic-support")
            settings = Settings.from_env()
            if getattr(request, "param", None) == "p03_only":
                with connect(settings) as conn:
                    migrations = Path(__file__).resolve().parents[1] / "migrations"
                    conn.execute(
                        (migrations / "001_ingestion.sql").read_text(encoding="utf-8")
                    )
                    conn.execute(
                        "CREATE TABLE schema_migrations (version text PRIMARY KEY)"
                    )
                    conn.execute(
                        "INSERT INTO schema_migrations (version) VALUES ('001_ingestion')"
                    )
            else:
                migrate(settings)

            with socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                server = uvicorn.Server(
                    uvicorn.Config(app, log_level="warning", lifespan="off")
                )
                thread = Thread(
                    target=server.run, kwargs={"sockets": [listener]}, daemon=True
                )
                thread.start()
                try:
                    deadline = time.monotonic() + 5
                    while (
                        not server.started
                        and thread.is_alive()
                        and time.monotonic() < deadline
                    ):
                        time.sleep(0.01)
                    assert server.started
                    with httpx.Client(
                        base_url=f"http://127.0.0.1:{listener.getsockname()[1]}"
                    ) as client:
                        yield settings, client
                finally:
                    server.should_exit = True
                    thread.join(timeout=5)
                    assert not thread.is_alive()
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))


class FakeEmbeddings:
    model_id = "synthetic-model-a"

    def encode(self, texts, batch_size):
        return [[1.0] + [0.0] * 383 for _ in texts]


@pytest.fixture
def vector_service(service, monkeypatch):
    settings, client = service
    with connect(settings) as conn:
        if not backfill.storage_ready(conn):
            pytest.skip("pgvector not provisioned")
    path = str(settings.source_storage.parent / "synthetic-model")
    fake = FakeEmbeddings()
    monkeypatch.setitem(embeddings._MODELS, str(Path(path).resolve()), fake)
    monkeypatch.setenv("AIGNITE_EMBEDDING_MODEL_PATH", path)
    return replace(settings, embedding_model_path=path), client, fake

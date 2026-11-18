from pathlib import Path

import psycopg
from psycopg.rows import DictRow, dict_row

from p03.config import Settings


def connect(settings: Settings) -> psycopg.Connection[DictRow]:
    if not settings.database_url:
        raise psycopg.OperationalError("DATABASE_URL must be configured")
    return psycopg.connect(
        settings.database_url, row_factory=dict_row, connect_timeout=5
    )


def migrate(settings: Settings) -> None:
    migration = Path(__file__).resolve().parents[1] / "migrations" / "001_ingestion.sql"
    with connect(settings) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(1601656512)")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY)"
        )
        if conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version = %s", (migration.stem,)
        ).fetchone():
            return
        conn.execute(migration.read_text(encoding="utf-8"))
        conn.execute(
            "INSERT INTO schema_migrations (version) VALUES (%s)", (migration.stem,)
        )


if __name__ == "__main__":
    migrate(Settings.from_env())

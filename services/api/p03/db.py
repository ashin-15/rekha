from pathlib import Path

import psycopg
from psycopg.rows import DictRow, dict_row

from p03.config import Settings
from p06.index import index_version


def connect(settings: Settings) -> psycopg.Connection[DictRow]:
    if not settings.database_url:
        raise psycopg.OperationalError("DATABASE_URL must be configured")
    return psycopg.connect(
        settings.database_url, row_factory=dict_row, connect_timeout=5
    )


def migrate(settings: Settings) -> None:
    migrations = Path(__file__).resolve().parents[1] / "migrations"
    with connect(settings) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(1601656512)")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY)"
        )
        applied = {
            row["version"]
            for row in conn.execute("SELECT version FROM schema_migrations")
        }
        for migration in sorted(migrations.glob("[0-9][0-9][0-9]_*.sql")):
            if migration.stem not in applied:
                # A DBA provisions pgvector in public. Leave this migration pending
                # on lexical-only deployments, so rerunning after provisioning works.
                if (
                    migration.stem == "006_embeddings"
                    and not conn.execute(
                        "SELECT to_regtype('public.vector') AS vector_type"
                    ).fetchone()["vector_type"]
                ):
                    continue
                conn.execute(migration.read_text(encoding="utf-8"))
                if migration.stem in {"003_evidence_graph", "004_findings"}:
                    with conn.cursor(name="graph_backfill") as versions:
                        versions.execute(
                            "SELECT id, canonical_text FROM source_versions "
                            "WHERE indexed_at IS NOT NULL"
                        )
                        for row in versions:
                            index_version(
                                conn,
                                row["id"],
                                row["canonical_text"],
                                include_claims=migration.stem == "004_findings",
                            )
                conn.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s)",
                    (migration.stem,),
                )


if __name__ == "__main__":
    migrate(Settings.from_env())

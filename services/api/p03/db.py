from pathlib import Path

import psycopg
from psycopg.rows import DictRow, dict_row

from p03 import catalog
from p03.config import Settings
from p03.source_origin import SOURCE_KIND_SQL
from p06.index import index_version
from p06.related_index import index_related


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
                if migration.stem == "008_related_work":
                    with conn.cursor(name="related_work_backfill") as versions:
                        versions.execute(
                            f"""
                            SELECT v.id, v.canonical_text, ({SOURCE_KIND_SQL}) AS source_kind
                            FROM documents d JOIN source_versions v ON v.id = d.active_version_id
                            WHERE d.deleted_at IS NULL
                              AND ({SOURCE_KIND_SQL}) IN ('backstage_yaml', 'markdown', 'ticket')
                            """
                        )
                        for row in versions:
                            kind, text = row["source_kind"], row["canonical_text"]
                            snapshot = (
                                catalog.parse(text) if kind == catalog.FORMAT else None
                            )
                            index_related(conn, row["id"], kind, text, snapshot)
                conn.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s)",
                    (migration.stem,),
                )


if __name__ == "__main__":
    migrate(Settings.from_env())

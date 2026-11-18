# PostgreSQL migrations

From `services/api`, set `DATABASE_URL` and run
`uv run --locked python -m p03.db`. The runner applies numbered migrations
in order, records their versions in the same transaction as the DDL, and
takes a transaction-scoped advisory lock.

- Migration 001 creates the ingestion schema in the configured search path.
- Migration 002 backfills full-text terms for existing chunks, preserves
  their identifiers, and indexes new chunks at insert time. It needs the
  PostgreSQL `pg_trgm` extension installed in `public`. The migration can
  install the extension if its role has permission. Keep the app and
  migration search paths pointed to the same application schema.

Stop P03 workers before upgrading. Apply the migration, then start the
updated API and workers together. The updated worker persists canonical text
before inserting its chunks in the same transaction.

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
- Migration 003 backfills typed assertions and aliases from indexed versions.
  It reuses existing evidence IDs where spans match and keeps extra graph
  citations out of keyword search ranking. Graph reads evaluate grants and
  active versions when they construct the response snapshot.
- Migration 004 backfills deterministic claim and review-date spans, and
  creates the issue-review audit table. Findings are generated only from
  active versions and current document grants; review records are retained
  independently of later evidence changes.
- Migration 005 adds immediate document tombstones and durable deletion jobs.
  The worker removes derived rows and unreferenced raw blobs after the
  tombstone commits; content-addressed blobs shared by another document stay
  available. Restarting the worker retries an interrupted cleanup.
- Migration 006 adds 384-dimensional chunk embeddings with cascading cleanup.
  It remains pending when `public.vector` is absent, preserving lexical-only
  deployments. A database administrator must install pgvector and run
  `CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;` first. Rerun
  the migration command afterward; previously applied migrations stay intact.
  This migration provisions storage only; embedding generation and retrieval
  are separate implementation tasks.
- Migration 007 adds the catalog source format, an optional YAML field path
  on evidence chunks, and versioned catalog entities. Deleting the source
  version removes its catalog entities during worker cleanup.

- Migration 008 adds a related-work index backed by exact source spans.
  It backfills active catalog, Markdown, and exported ticket versions while
  preserving existing citation IDs when spans match. Physical evidence
  deletion cascades to the association index.

- Migration 009 stores the desired source version for connector documents.
  This fences late ingestion jobs and permits a provider to revert to
  previously indexed content while preserving citation provenance.

- Migration 010 marks model assertions and adds one durable proposal job
  per source version. Existing deterministic assertions retain their review
  status and graph behavior. Physical source cleanup cascades to jobs.

- Migration 014 adds personal-workspace Gemini opt-in and encrypted key pools.
  Existing workspaces start with Gemini disabled.

Stop workers before upgrading. Apply the migration, then start the updated API
and workers together. The worker handles ingestion and deletion jobs.

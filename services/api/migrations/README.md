# PostgreSQL migrations

From `services/api`, set `DATABASE_URL` and run
`uv run --locked python -m p03.db`. Migration 001 creates the ingestion
schema in the configured PostgreSQL search path. The runner records the
version in the same transaction as the DDL and takes a transaction-scoped
advisory lock, so concurrent or repeated invocations are safe. The migration
role needs permission to create objects in the configured schema.

Migration 001 uses PostgreSQL without extensions. P04 owns subsequent
retrieval schema migrations and any approved pgvector requirements.

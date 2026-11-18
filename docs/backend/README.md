# Backend startup and ingestion

P03 implements OpenAPI 0.1.0 intake and ingestion-job polling. Run the API
and worker from `services/api` with Python 3.12 or newer, uv, a PostgreSQL
database, and a private filesystem directory shared by both processes.
Set `DATABASE_URL` and `SOURCE_STORAGE_DIR` in both process environments.
Use an absolute storage path if the services start from different directories.
The application expects process environment variables. Keep the database and
uploads outside Git and restrict access to the user running these processes.

Set distinct opaque `AIGNITE_ENGINEERING_CREDENTIAL` and
`AIGNITE_SUPPORT_CREDENTIAL` values in the API environment. An unset
credential disables that persona. The API determines the principal and
workspace from the bearer token. Engineering can ingest. The importer grants
the Engineering principal access to the documents it creates. Support is
read-only, and later read routes need explicit grants for any Support-visible
sources. Job polling requires ownership and at least one currently granted
source. The worker runs with trusted storage and database access.

```sh
cd services/api
uv sync --locked
uv run --locked python -m p03.db
uv run --locked uvicorn main:app --host 127.0.0.1 --port 8000
```

In a second terminal with the same database and storage settings:

```sh
cd services/api
uv run --locked python -m p03.worker
```

Use `python -m p03.worker --once` through uv to claim at most one job. For a
manual smoke check, create a synthetic UTF-8 text file, upload it, and poll
the returned ID with Engineering's credential:

```sh
curl -fsS http://127.0.0.1:8000/v1/ingestions \
  -H "Authorization: Bearer ${AIGNITE_ENGINEERING_CREDENTIAL}" \
  -F format=text -F source_key=synthetic-smoke -F file=@/tmp/aignite-smoke.txt

curl -fsS "http://127.0.0.1:8000/v1/jobs/${AIGNITE_SMOKE_JOB_ID}" \
  -H "Authorization: Bearer ${AIGNITE_ENGINEERING_CREDENTIAL}"
```

## Persistence and recovery

- Intake accepts Markdown, plain text, and version-1 ticket/message JSON.
  The file limit is 2 MiB and an export may contain up to 50 records. Partial
  exports return generic row errors by input index.
- PostgreSQL stores workspace-scoped source identities, immutable versions,
  grants, ingestion jobs, and exact character and line spans. The content
  key is SHA-256 over original file bytes or canonical JSON for an export
  record. LF normalization applies to canonical text. Repeated content
  reuses its version, including historical content. That retry leaves the
  active version as-is.
- Raw blobs use a private content-addressed directory. Writes are atomic and
  durable before the queue transaction commits. A crash or SQL rollback
  between writing a blob and committing a job may leave an unreferenced
  blob. Preserve referenced blobs and back up PostgreSQL with the volume.
  Automated orphan collection is pending.
- A worker claims a job for 30 seconds with a unique lease token, renews
  around each source, and resumes pending items after lease expiry. A stale
  worker cannot write after reclamation. After three claims, an expired job
  fails its remaining items. A retry of its upload reuses already indexed
  versions. Chunk insertion, activation, and the per-source result commit
  together. Failed replacements preserve the previous active version, and
  an older job finishing late cannot displace a newer active version.
- P03 publishes LF-normalized text and exact spans. Retrieval indexes,
  embeddings, cited QA, and the evidence read route are P04 work. The
  document deletion endpoint and physical cleanup are pending.

[Backend integration tests](../../services/api/tests/README.md) cover the HTTP
and worker paths. [P04 kickoff](feature-prompts/P04.md) describes the next task.

# Neon-backed local workspace

The web application, Python API and ingestion worker run locally. Neon hosts
PostgreSQL. The API and worker also require the same persistent private source
storage directory. This setup uses OpenAPI `0.1.0`. For private account
workspaces, configure [email signup and sign-in with Managed Better Auth](email-sign-in.md).
For a synthetic rehearsal, use the optional demo credentials below.

From the repository root, install dependencies with `npm ci`,
`npm --prefix apps/web ci`, and `uv sync --locked --directory services/api`.
Link the intended Neon branch and run `npx neon env pull` to populate the
ignored root `.env.local`. Keep its contents private. The commands below load
that file with `uv`, and existing process environment variables take precedence.

For the synthetic demo, configure distinct `AIGNITE_ENGINEERING_CREDENTIAL`
and `AIGNITE_SUPPORT_CREDENTIAL` values in your shell or in `.env.local`. Set
`SOURCE_STORAGE_DIR` to the same absolute private directory for both the API
and worker. Without those credentials, the associated sessions are disabled.
The default storage directory is `services/api/private/uploads` when started
with these commands. Preserve that storage alongside database backups.

Apply the migrations before starting the API and worker. The migration command
uses `DATABASE_URL_UNPOOLED`; API and worker use `DATABASE_URL`. Stop workers
before applying migrations to an existing deployment.

```sh
npm run neon:migrate
npm run build
```

In three separate terminals from the repository root, run:

```sh
npm run neon:api
npm run neon:worker
npm run neon:web
```

Set the same `AIGNITE_WORKSPACE_SIGNING_SECRET` in the API and web environments
as described in the sign-in guide. Each signed-in user gets a personal
workspace. For a synthetic demo with shared personas, run
`AIGNITE_DEMO_CREDENTIAL_LOGIN=1 npm run neon:web` with Neon Auth settings omitted.

## Historical verification

The November 20, 2026 run applied migrations through `005` to the Neon
production branch. A separate Neon branch passed a synthetic upload, worker
indexing, search, and browser citation smoke check. The full 56-source seed timed out
over the remote connection and remains unverified for Neon. The workspace's
demo credentials and local storage arrangement need a separate deployment and
identity design for shared production use.

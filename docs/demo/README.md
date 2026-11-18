# Synthetic demo runbook

The demo follows a proposed retirement of legacy session tokens on the
Production Auth API. Use the P02 synthetic corpus and a disposable
workspace. The live run exercises OpenAPI `0.1.0` through P07b.

## Start the live demo

1. From the repository root, install web dependencies with
   `npm --prefix apps/web ci`.
2. Follow the [backend setup](../backend/README.md) to configure a fresh
   PostgreSQL database with `pg_trgm`, apply migrations, and start the API
   on port 8000 and the ingestion worker. Configure distinct Engineering
   and Support credentials and use private upload storage.
3. In a shell with the same `DATABASE_URL`, set
   `AIGNITE_E2E_ENGINEERING_CREDENTIAL` to the configured Engineering
   credential. From the repository root, seed through the live API.

   ```sh
   uv run --isolated --no-project --with 'httpx>=0.28,<1' --with 'psycopg[binary]>=3.2,<4' \
     python tests/e2e/p05_seed.py --api-base http://127.0.0.1:8000
   ```

   The seeder waits for indexing and verifies 56 source versions. It
   assigns 38 Support grants from the synthetic manifest.
4. Start the web workspace from the repository root.

   ```sh
   AIGNITE_MODE=live AIGNITE_API_BASE_URL=http://127.0.0.1:8000 npm --prefix apps/web run dev
   ```

   Open <http://localhost:3000> and connect with the Engineering credential.

## Walk through the change

1. **Intake.** Upload
   [the Ordering checkout runbook](../../fixtures/p02a/02-ordering.md)
   as Markdown with source key `ordering`. Wait for the job to complete.
   This is a repeat upload of a seeded fixture.
2. **Cited answer.** Ask “What must Ordering obtain before confirming a
   production checkout?” Open a source citation and point out the exact
   version, quote, and line range.
3. **Impact.** Choose **Trace impact**, find `Production Auth API`, and
   select it. Enter `Retire legacy token issuance.` as the proposed
   change, **Production** as the environment, **2026-11-20 12:00 UTC** as
   the effective time, and **3** as the hop limit. Show the direct path to
   Ordering and the indirect path through Invoicing to Support Console.
   Open the evidence for a dependency and an owner.

The [browser acceptance guide](../../tests/e2e/README.md) gives the live
G1 and impact verification commands. Documentation conflict and review
workflows are planned for P08a/P08b.

## Mock fallback

If the live stack is unavailable, stop the live frontend and start the
workspace in mock mode. Keep the **Mock workspace** label visible.

```sh
AIGNITE_MODE=mock npm --prefix apps/web run dev
```

The same question uses a canned answer. The impact form is prefilled for
the synthetic Auth example. Choose one hop to show a traversal cutoff.
Uploads simulate indexing progress.

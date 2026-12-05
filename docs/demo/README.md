# Synthetic demo runbook

The demo follows a proposed retirement of legacy session tokens on the
Production Auth API. Use the P02 synthetic corpus and a disposable
workspace with OpenAPI `0.1.0`. For a rehearsal, pin the same candidate for
the clean boots, walkthroughs, and recorded backup. The Milestone 4
production deployment has its own verification record.
[Production release](../product/milestone-4-production.md)

For a separate upload-first walkthrough, use the
[Kubernetes change demo](kubernetes-data.md).

## Start the live demo

1. From a fresh checkout at the candidate revision, run
   `npm --prefix apps/web ci` and `npm --prefix apps/web run build` from
   the repository root.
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
   (cd apps/web && \
     AIGNITE_MODE=live AIGNITE_DEMO_CREDENTIAL_LOGIN=1 AIGNITE_API_BASE_URL=http://127.0.0.1:8000 \
     node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3000)
   ```

   Leave the Neon Auth settings unset for this synthetic rehearsal. Open
   <http://127.0.0.1:3000> and connect with the Engineering credential.

### Configure the model-backed candidate

Use a pinned candidate that includes the P10 backend model modes. In a
dedicated terminal, start Ollama on loopback with a separate model store:

```sh
export OLLAMA_HOST=127.0.0.1:11436
export OLLAMA_MODELS="$(mktemp -d /tmp/aignite-g5-models.XXXXXXXX)"
export OLLAMA_NO_CLOUD=1 OLLAMA_NOPRUNE=1
ollama serve
```

If that store is empty, run
`OLLAMA_HOST=127.0.0.1:11436 ollama pull qwen2.5:3b` in another terminal.
Record the weight download separately from the boot. Verify the model
digest returned by `curl -fsS http://127.0.0.1:11436/api/tags` against the
[G5 verification record](../product/g5-verification.md). Set these
variables in the API terminal before starting the live stack:

```sh
export AIGNITE_EXPERIMENT_ANSWER_MODE=retrieval-only
export AIGNITE_EXPERIMENT_OLLAMA_MODEL=qwen2.5:3b
export AIGNITE_EXPERIMENT_OLLAMA_PORT=11436
```

Use the same model digest and mode for both boots and both rehearsals.
Record whether the model was warmed before each timed walkthrough.

## Walk through the change

1. **Import a source.** Open **Knowledge Hub**, choose **+ Import Source**,
   and select
   [the Ordering checkout runbook](../../fixtures/p02a/02-ordering.md)
   as Markdown with source key `ordering`. Select **Import sources** and wait
   for **Import complete**.
   This is a repeat upload of a seeded fixture.
2. **Cited answer.** Open **Ask Rekha**, choose **Ask a question**, and ask
   “What does Ordering request before confirming a
   production checkout?” Open a source citation and point out the exact
   version, quote, and line range.
3. **Impact.** Open **Impact Studio**, find `Production Auth API`, and
   select it. Enter `Retire legacy token issuance.` as the proposed
   change, **Production** as the environment, **2026-11-20 12:00 UTC** as
   the effective time, and **3** as the hop limit. Choose **Analyze change**
   to open the Change Brief. Scan the affected systems and documented owners.
   Select Ordering to see its direct dependency and open the exact passage.
   Expand **View dependency map** and select Support Console to highlight its
   indirect path through Invoicing. Open the owner evidence.
4. **Cited findings.** In the Change Brief, choose **Load open findings**.
   Open both cited passages for the legacy token lifetime conflict. Note the
   coverage message for findings whose connection to the change is unverified.
   To record a review with a synthetic reason, open the **Knowledge Health**
   desk, filter to conflicts, and refresh after recording the decision.
5. **Permissions.** Select **Disconnect**, connect with the Support credential,
   and reload findings. Show that Support sees only granted evidence and
   cannot record a review.

Use the [browser acceptance guide](../../tests/e2e/README.md) for live
regression checks, including source replacement and deletion.

## G5 rehearsal record

G5 passed on the frozen P10 candidate with two clean automated boots and
two timed live browser walkthroughs. To reproduce them, start each run
from a fresh checkout with an empty disposable database and separate
private upload storage. Record the candidate, machine, start-to-seed
duration, exact commands, and any recovery. Time each walkthrough from
opening the live workspace through the final permission check.

Use the [automated walkthrough](../../tests/e2e/p10_g5_walkthrough.py)
against a fresh seed. It records a review and checks that Support receives
a 403 when trying to review a visible finding.

```sh
uv run --isolated --no-project --with playwright==1.65.2 \
  python tests/e2e/p10_g5_walkthrough.py --base http://127.0.0.1:3000
```

Run the refreshed G4 evaluator before reviews or other source mutations.
To reproduce the extractive baseline after seeding, collect answer latency
over loopback with the pinned baseline API and both E2E credentials:

```sh
services/api/.venv/bin/python tests/e2e/p10_g5_timing.py \
  --api-base http://127.0.0.1:8000 \
  --candidate "$(git rev-parse HEAD)" --hardware '<machine and CPU>' \
  > /tmp/aignite-g5-timing.json
```

Record median, p95, maximum, and the measurement boundary. The extractive
baseline has no model calls or token meter. For G5 closure, use the
model-backed candidate and record its model identity and provider-reported
input and output tokens alongside latency for at least 20 live runs.

See the [P10 G5 verification record](../product/g5-verification.md) for the
passed checks, candidate identity, and closure decision.

## Mock fallback

If the live stack is unavailable, stop the live frontend and start the
workspace in mock mode. Keep the **Mock workspace** label visible.

```sh
AIGNITE_MODE=mock npm --prefix apps/web run dev
```

The same question uses a canned answer. The impact form is prefilled for
the synthetic Auth example. Choose one hop to show a traversal cutoff.
Uploads simulate indexing progress.

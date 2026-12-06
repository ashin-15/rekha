<p align="center">
  <img src=".github/assets/rekha-logo.png" alt="Rekha (രേഖ) logo" width="300">
</p>

# Rekha

**Before you change a system, find out what depends on it.**

Rekha is an enterprise change intelligence workbench. It turns runbooks,
policies, and ticket exports into searchable evidence and a dependency map.
Release owners can trace which workflows a change could affect, find their
documented owners, and open the exact passage behind each dependency.

[Run locally](#run-locally) · [Explore the demo](#what-the-demo-shows) · [Architecture](docs/ARCHITECTURE.md)

![Impact Studio shows affected systems, their documented owners, and the evidence behind the selected dependency.](.github/assets/readme/impact-studio.png)

*Impact Studio in the local mock workspace, using synthetic data.*

## Run locally

### Quick preview

Use Node.js 22 or newer and npm. From the repository root:

```sh
npm --prefix apps/web ci
AIGNITE_MODE=mock NEON_AUTH_BASE_URL= NEON_AUTH_COOKIE_SECRET= AIGNITE_GOOGLE_LOGIN=0 \
  npm --prefix apps/web run dev -- --hostname 127.0.0.1
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000). Choose **Impact Studio**
and select **Analyze change** to see the prefilled Auth API example. In
**Ask Rekha**, search for `ordering checkout` and open a citation. The mock
uses sample answers and simulates indexing. It requires no account or database.

### Live local stack

Use Node.js 22 or newer, npm, Python 3.12 or newer, uv, and a running local
PostgreSQL instance with `pg_trgm` available. Create a development database
with a role that can install the extension. The example assumes your current
OS user can connect using the local PostgreSQL socket.

```sh
npm --prefix apps/web ci
createdb rekha_local
```

If you already have a development database, use its connection URL instead.
Set these values in each backend terminal. Use an absolute upload directory
outside the repository.

```sh
export DATABASE_URL='postgresql:///rekha_local'
export SOURCE_STORAGE_DIR="$HOME/.local/share/rekha-dev/uploads"
export AIGNITE_ENGINEERING_CREDENTIAL='rekha-local-engineering'
export AIGNITE_SUPPORT_CREDENTIAL='rekha-local-support'
```

The two credentials above are examples for a local loopback setup. In the
first terminal, install the locked API dependencies, migrate, and start FastAPI:

```sh
cd services/api
uv sync --locked
uv run --locked python -m p03.db
uv run --locked uvicorn main:app --host 127.0.0.1 --port 8000
```

In a second terminal, set the same backend environment variables and start the
worker from the repository root:

```sh
cd services/api
uv run --locked python -m p03.worker
```

In a third terminal, start the web app from the repository root:

```sh
AIGNITE_MODE=live AIGNITE_DEMO_CREDENTIAL_LOGIN=1 AIGNITE_API_BASE_URL=http://127.0.0.1:8000 \
  NEON_AUTH_BASE_URL= NEON_AUTH_COOKIE_SECRET= AIGNITE_GOOGLE_LOGIN=0 \
  npm --prefix apps/web run dev -- --hostname 127.0.0.1
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000), paste your Engineering
credential into **API session credential**, and select **Connect**. Import
[the sample Ordering runbook](fixtures/p02a/02-ordering.md) in **Knowledge Hub**.
After **Import complete** appears, search for `ordering checkout` in
**Ask Rekha** and open the source citation.

For a populated workspace, use the synthetic seeder. For local email or Google
sign-in, configure Neon Auth instead of demo credential login.
[Seed the demo](docs/demo/README.md#start-the-live-demo) ·
[Neon development setup](docs/product/neon-setup.md) ·
[Backend configuration](docs/backend/README.md)

## Workspace in action

<table>
  <tr>
    <td width="50%"><strong>Knowledge Graph</strong></td>
    <td width="50%"><strong>Source citation</strong></td>
  </tr>
  <tr>
    <td><a href=".github/assets/readme/knowledge-graph.png"><img src=".github/assets/readme/knowledge-graph.png" alt="Knowledge Graph shows labeled relationships around the Production Auth API." width="700"></a></td>
    <td><a href=".github/assets/readme/source-citation.png"><img src=".github/assets/readme/source-citation.png" alt="Ask Rekha shows a search result beside the cited passage, source version, and line numbers." width="700"></a></td>
  </tr>
</table>

*Screenshots from the local mock workspace. Select either image to enlarge it.*

## The problem

You’re about to retire legacy login tokens. The Auth runbook explains how
to turn them off. The teams still using them are documented across
Engineering, Finance, and Support. Two production policies even disagree
on how long the tokens last. Before approving the change, someone has to
piece together the dependencies, find the people to involve, and resolve
the conflicting guidance.

## What the demo shows

1. **Ask a question.** Ask what Ordering needs before confirming a production
   checkout. Open the cited passage to see the exact source and version.
2. **Trace the change.** Start at the Production Auth API. Ordering and
   Invoicing depend on it directly. Support Console depends on it through
   Invoicing. Open the source evidence for each hop and the documented owners.
3. **Review the conflict.** Compare the two production policies that give
   token lifetimes of 30 and 60 minutes. Record a review decision and
   reload to see it persist.
4. **Switch to Support.** See the same workspace with only the granted
   evidence and read-only access to findings.

When the available passages can’t support an answer, Rekha abstains. Its
impact view follows documented dependencies so reviewers can check the
evidence before acting.

[Demo runbook](docs/demo/README.md) · [Judging deck](docs/demo/hackathon/Rekha-Judging-Deck.pptx)

## What we verified

These results come from recorded live runs on the synthetic evaluation
corpus.

| Check | Recorded result |
| --- | --- |
| Browser impact trace | 3/3 scenarios passed. All 8 displayed dependency hops matched their labeled evidence. |
| Browser conflict detection | 4/4 labeled conflicts surfaced. None of the 4 decoys were flagged. Both passages opened for every alert. |
| Refreshed trust evaluation | 44/48 cases passed overall, including 12/16 on holdout. All 114 displayed citations resolved, and all 35 direct permission probes passed. |

The demo uses the live extractive answerer by default. Model-backed
answering remains experimental. G5 passed for the frozen P10 candidate
with two clean automated boots, two timed live browser walkthroughs, and
26 model calls with measured latency and provider token counts.
[Evaluation gates](docs/ROADMAP.md#evaluation-gates) ·
[Rehearsal and model comparison](docs/product/g5-verification.md)

## How it works

The Next.js and TypeScript workspace talks to a FastAPI backend under
OpenAPI `0.1.0`. A Python worker indexes Markdown, text, structured ticket or message
exports, and Backstage catalog snapshots. PostgreSQL stores versioned passages, access
grants, documented relationships, and reviews. Each displayed dependency
can be traced to the source passage that supports it.
[Architecture](docs/ARCHITECTURE.md) · [OpenAPI contract](packages/contracts/README.md)

**Reviewed edge proposals.** An optional local model proposes relationships
from indexed passages. Engineering can inspect the cited passage and accept
or reject each proposal in Knowledge Health. Impact analysis uses accepted evidence
that the current viewer can open. [Worker setup and scope](docs/backend/r7-edge-proposals.md)

**WebDAV integration.** Knowledge Hub can test and sync a configured WebDAV
collection. The ingestion worker applies the provider’s permissions before
indexing and updates access on subsequent syncs.
[WebDAV setup](docs/backend/r6-connector-pilot.md#knowledge-hub-administration)

**AI in signed-in workspaces.** Deployments can enable Groq and paid Gemini
for cited excerpt selection in Ask Rekha and on-demand document highlights in
Knowledge Hub. [Provider setup and rollout](docs/backend/workspace-gemini.md)

## For contributors

Use the [workspace guide](apps/web/README.md) and
[browser acceptance guide](tests/e2e/README.md) for UI workflows, the
[backend suite](services/api/tests/README.md) for API and worker checks, and
the [development roadmap](docs/product/development-roadmap.md) before editing.
For optional local semantic search, see the [vector setup guide](docs/backend/vector-search.md).

Restore the project’s pinned coding-agent skills from the repository root
with `npx skills install --frozen-lockfile` and inspect them with
`npx skills list`. [Skill lockfile](skills-lock.json)

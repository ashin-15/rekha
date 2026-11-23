<p align="center">
  <img src=".github/assets/rekha-logo.png" alt="Rekha (രേഖ) logo" width="300">
</p>

# Rekha

**Before you change a system, find out what depends on it.**

Rekha is an enterprise change intelligence workbench. It turns runbooks,
policies, and ticket exports into searchable evidence and a dependency map.
Release owners can trace which workflows a change could affect, find their
documented owners, and open the exact passage behind each dependency.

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

## Try Rekha

**Quick preview.** From the repository root, run the labeled mock workspace
with Node.js 22 or newer and npm.

```sh
npm --prefix apps/web ci
AIGNITE_MODE=mock npm --prefix apps/web run dev
```

Open <http://localhost:3000> and choose **Trace impact** for the prefilled
Auth API example. Mock answers are canned and indexing is simulated.

**Live demo.** Use Python 3.12 or newer, uv, and a disposable PostgreSQL
database with `pg_trgm`. The backend guide covers migrations, credentials,
and starting the API and worker. The runbook covers loading the synthetic
corpus and launching the live workspace. [Backend setup](docs/backend/README.md) ·
[Live demo setup](docs/demo/README.md#start-the-live-demo)

**Read-only connector pilot.** The WebDAV connector synchronizes Markdown
files from one collection. It checks each file with separate Engineering and
Support credentials to determine who can see its indexed passages. Run the
connector alongside the worker for periodic reconciliation.
[Connector setup and limitations](docs/backend/r6-connector-pilot.md)

## How it works

The Next.js and TypeScript workspace talks to a FastAPI backend under
OpenAPI `0.1.0`. A Python worker indexes Markdown, text, structured ticket or message
exports, and Backstage catalog snapshots. PostgreSQL stores versioned passages, access
grants, documented relationships, and reviews. Each displayed dependency
can be traced to the source passage that supports it.
[Architecture](docs/ARCHITECTURE.md) · [OpenAPI contract](packages/contracts/README.md)

**Reviewed edge proposals.** An optional local model proposes relationships
from indexed passages. Engineering can inspect the cited passage and accept
or reject each proposal in Findings. Impact analysis uses accepted evidence
that the current viewer can open. [Worker setup and scope](docs/backend/r7-edge-proposals.md)

## For contributors

Use the [workspace guide](apps/web/README.md) and
[browser acceptance guide](tests/e2e/README.md) for UI workflows, the
[backend suite](services/api/tests/README.md) for API and worker checks, and
the [ownership guide](docs/OWNERSHIP.md) and [backlog](docs/BACKLOG.md)
before editing. See the [local checks](docs/OWNERSHIP.md#local-checks) for
the handoff workflow.

Restore the project’s pinned coding-agent skills from the repository root
with `npx skills install --frozen-lockfile` and inspect them with
`npx skills list`. [Skill lockfile](skills-lock.json)

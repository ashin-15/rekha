# Aignite 2026

Aignite helps teams investigate a proposed system change using cited source
passages, documented dependencies, and source-backed owners. The workspace
supports source intake and indexing status, permission-scoped search, cited
answers and abstentions, and impact paths with evidence for each hop.

The current implementation uses OpenAPI `0.1.0` and is integrated through
P09b. The live workspace also supports conflict and freshness findings,
human reviews, and source replacement and deletion. G1 through G4 have
passed. P10 adds opt-in local model answering for synthetic evaluation.
The [G5 verification record](docs/product/g5-verification.md) tracks the
matched comparison, live token measurements and remaining rehearsals.

## Local startup

Use Node.js 22 or newer with npm and Python 3.12 or newer with uv.

### Try the synthetic workspace

From the repository root, install the locked web dependencies and start
labeled mock mode. Open <http://localhost:3000>.

```sh
npm --prefix apps/web ci
AIGNITE_MODE=mock npm --prefix apps/web run dev
```

### Run with the live API

Create a disposable PostgreSQL database with `pg_trgm` available. Follow
the [backend setup](docs/backend/README.md) to configure the database,
private upload storage and demo credentials, apply migrations, and start
the API and ingestion worker. In a separate terminal at the repository root:

```sh
AIGNITE_MODE=live AIGNITE_API_BASE_URL=http://127.0.0.1:8000 npm --prefix apps/web run dev
```

Open <http://localhost:3000> and connect with the configured Engineering
session credential. Use the [demo runbook](docs/demo/README.md) to load the
synthetic corpus and walk through intake, answers, and impact. See the
[workspace guide](apps/web/README.md) for more UI examples.

## Working areas

| Path | Responsibility |
| --- | --- |
| `apps/web/` | Ashin's Next.js/TypeScript web application |
| `services/api/` | Backend under Ashin's control, with Theertha leading implementation |
| `fixtures/`, `tests/e2e/` | Ashin's synthetic evaluation corpus and acceptance journeys |
| `packages/contracts/` | Shared OpenAPI and examples, edited by Ashin after joint review |
| `docs/`, `scripts/` | Owned documentation and local ownership checker |

Start with [ownership](docs/OWNERSHIP.md) and the [backlog](docs/BACKLOG.md).
Both developers should use separate working copies and start from the same
baseline commit. Use the [Ashin prompt](docs/agent-prompts/ashin.md) or the
[Theertha prompt](docs/agent-prompts/theertha.md). Use the approved [OpenAPI contract](packages/contracts/README.md)
when changing consumers or implementing endpoints. When Ashin takes over a backend task, use the
[Ashin backend prompt](docs/agent-prompts/ashin-backend.md) after handoff.

- [MVP requirements and acceptance criteria](docs/REQUIREMENTS.md)
- [Architecture and API status](docs/ARCHITECTURE.md)
- [Nov 19 to Dec 13 roadmap](docs/ROADMAP.md)
- [Decisions and open questions](docs/DECISIONS.md)
- [Research summary and source reports](docs/RESEARCH.md)

## Shared coding-agent skills

The project lockfile, [skills-lock.json](skills-lock.json), pins the upstream
revision and content hash of each skill. After cloning, restore the project
skills from the repository root:

```sh
npx skills install --frozen-lockfile
npx skills list
```

This installs the locked skills into `.agents/skills/` for that checkout.
Install from a fresh checkout to reproduce the locked set. Git shares the
lockfile; local agent files and installed copies stay ignored.
[Skills CLI reference](https://github.com/vercel-labs/skills/blob/main/docs/commands.md)

## Verification

Run the [local ownership checks](docs/OWNERSHIP.md#local-checks) and
`git diff --check` before handoff. Run `npm --prefix apps/web run typecheck`
and `npm --prefix apps/web run build` for web changes. Use the
[backend HTTP and worker checks](services/api/tests/README.md),
[OpenAPI example validator](packages/contracts/README.md#validate-a-contract-change),
and [browser acceptance journeys](tests/e2e/README.md) for the affected flow.

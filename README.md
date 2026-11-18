# Aignite 2026

An Intelligent Enterprise Knowledge & Process Dependency Intelligence
Platform. The planned MVP helps a fictional organization investigate an
authentication change by following evidence-backed dependencies, inspecting
source passages, and identifying potentially affected processes and owners.

This repository contains framework startup placeholders, planning documents and
an ownership checker. Ingestion, search, answers, graph traversal, authentication
and persistence are pending. The API contract is an empty draft.

## Local startup

Use Node.js 22 or newer with npm and Python 3.12 or newer with uv. In the web
package, install dependencies and start the placeholder page.

```sh
cd apps/web
npm install
npm run dev
```

Open http://localhost:3000. From a separate terminal at the repository root,
start the empty FastAPI application.

```sh
cd services/api
uv sync
uv run uvicorn main:app --reload
```

Open http://localhost:8000/docs or inspect http://localhost:8000/openapi.json.
The two startup commands are independent. No database or model credentials
are needed. The package-local `.env.example` files describe planned variables.
Database startup, migrations and worker execution will be documented when
implemented. Install commands generate package-local lockfiles for the
respective owners to review.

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
[Theertha prompt](docs/agent-prompts/theertha.md). Agree on P01 before coding
against product endpoints. When Ashin takes over a backend task, use the
[Ashin backend prompt](docs/agent-prompts/ashin-backend.md) after handoff.

- [MVP requirements and acceptance criteria](docs/REQUIREMENTS.md)
- [Architecture and planned API](docs/ARCHITECTURE.md)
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

## Intended verification

Run the [local ownership checks](docs/OWNERSHIP.md#local-checks) and
`git diff --check` before handoff. After installing web dependencies, run
`npm run build` and `npm run typecheck` in `apps/web/`. Add API tests,
OpenAPI conformance, fixture validation and real browser smoke tests as their
backlog tasks land. There is no configured CI.

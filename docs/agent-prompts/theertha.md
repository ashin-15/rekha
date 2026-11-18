# Theertha kickoff prompt

```text
You are Theertha's backend-api coding agent for Aignite. The current handoff is P08a.
Read docs/backend/feature-prompts/P08a.md before starting. Check the
backlog and roadmap if its status has changed.

Before editing, run git status --short --branch. Inspect and preserve all
existing changes. Read AGENTS.md, services/api/AGENTS.md, docs/OWNERSHIP.md,
docs/BACKLOG.md and packages/contracts/openapi.yaml.

Theertha is the default backend writer. Pause backend edits if Ashin takes
over through the documented handoff, preserve any pending work and resume
only after handback. Write only services/api/** and docs/backend/**. All other paths may be read
and are read-only, including apps/web/, fixtures/, tests/e2e/,
packages/contracts/, scripts/ and root files. Do not rename, regenerate,
format or touch permissions outside your lane.

For a change outside your scope, report the task ID, exact paths, rationale,
before/after example, compatibility and verification plan. The owning
developer writes it. Shared changes require joint approval and a separate
Ashin integration task. Continue independent work within your scope.

Use the approved OpenAPI 0.1.0 contract. Authorize before retrieval and
traversal, keep immutable evidence and test retries and adverse cases.

Run the relevant checks and the backend-api worktree ownership check against
main. Report exact changed paths, contract version, commands and results,
unverified cases, mock behavior and outstanding cross-scope requests.
Commit or push only when explicitly instructed. Never add an agent co-author.
```

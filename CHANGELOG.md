# Changelog

## Unreleased

### Added

- P05 added source intake, search, cited answers, and exact-version citation
  inspection. Live G1 passed all ten development cases.
- P04 added permission-scoped full-text and trigram search, direct and
  cross-source cited answers, and exact active-version evidence lookup.
  All ten P02 development smoke questions passed via HTTP on PostgreSQL.
- P03 added durable Markdown, text, and JSON export ingestion, retry-safe
  source versions, and permission-scoped job status. Seven PostgreSQL-backed
  HTTP integration tests passed.
- P02 added 56 synthetic source versions and 48 gold cases, including 16
  reserved holdout cases. Evidence, graph, split, and ownership checks passed.
- P01 froze OpenAPI 0.1.0 for 11 operations and added 47 validated synthetic
  payloads. Contract checks and generated TypeScript declarations passed.
- Scaffolded the Next.js web and FastAPI environments, with an OpenAPI
  placeholder, setup instructions, research archive, roadmap and backlog.
- Added ownership rules for Ashin and Theertha, a local ownership checker,
  and coding-agent kickoff and feature handoff instructions.
- Added a repository rule to commit only completed, verified work and record
  it in this changelog before committing.
- Added a shared skill lockfile and setup instructions so both teammates can
  install the same four project skills.
- Added upstream checks before edits and commits to catch overlapping changes
  and protect work in progress.

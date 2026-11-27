# Repository ownership

Ashin owns the repository and approves changes across all lanes. Theertha
leads backend implementation. Each task names one lane and its writable paths.

| Lane | Writable paths |
| --- | --- |
| `ashin-product` | `apps/web/**`, `fixtures/**`, `tests/e2e/**`, `docs/product/**`, `docs/demo/**` |
| `backend-api` | `services/api/**`, `docs/backend/**` |
| `ashin-integration` | `packages/contracts/**`, `.github/**`, `infra/**`, `scripts/**`, `docs/agent-prompts/**`, `docs/research/**`, and shared files listed in the [ownership checker](../scripts/check_ownership.py) |

Use [repository instructions](../AGENTS.md) for the upstream check, documentation
maintenance, and feature handoff. Preserve the archived research and existing work.

## Backend control and handoff

Ashin owns the backend backlog and review and may take over an explicitly
scoped task. Record the writable paths, active writer, completion criteria,
existing changes, and outstanding checks before transferring work.

## Shared change procedure

Document the exact paths, affected consumers, compatibility, and verification
plan for Ashin's approval. Use a separate integration task for shared changes.
For an API change, agree on the versioned contract and examples before
updating the backend and web consumers in their respective lanes.

## Changelog handoff

Product and backend tasks propose one Unreleased entry describing the
completed outcome and task ID, where available. Ashin records it through the
integration lane. Follow the [commit rule](../AGENTS.md#commit-and-changelog-rule).

## Local checks

From the repository root, run the ownership checker with the applicable lane
and integration base. For example:

```sh
python3 scripts/check_ownership.py --owner ashin-product --base main --worktree
```

The checker verifies path assignments. Review approvals and changes in the
handoff and diff.

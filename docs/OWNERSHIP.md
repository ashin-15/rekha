# File ownership

Ashin is the sole owner and approving authority for all repository paths.
The lanes define which paths a task can edit.

Every tracked file must match exactly one row below. Git tracks files, so
containers such as `apps/`, `services/`, `tests/`, `packages/` and `docs/`
derive their boundaries from the listed children. A subtree rule includes every
file beneath the named directory. Unlisted locations are denied by default.

| Lane | Sole writer | Exact allowlist | Examples |
| --- | --- | --- | --- |
| `ashin-product` | Ashin | `apps/web/**`, `fixtures/**`, `tests/e2e/**`, `docs/product/**`, `docs/demo/**` | Web manifest/lockfile, generated web client, synthetic corpus, browser journeys, evaluation report |
| `backend-api` | Ashin | `services/api/**`, `docs/backend/**` | API, worker, migrations, backend tests and `uv.lock` |
| `ashin-integration` | Ashin | `packages/contracts/**`, `.github/**`, `infra/**`, `scripts/**`, `docs/agent-prompts/**`, `docs/research/**` | OpenAPI, shared examples, CI, orchestration, ownership checker, prompts and research archive |
| `ashin-integration` | Ashin | `AGENTS.md`, `README.md`, `CHANGELOG.md`, `.gitignore`, `.env.example`, `skills-lock.json`, `docs/ARCHITECTURE.md`, `docs/BACKLOG.md`, `docs/DECISIONS.md`, `docs/OWNERSHIP.md`, `docs/REQUIREMENTS.md`, `docs/RESEARCH.md`, `docs/ROADMAP.md` | Shared project instructions, changelog, skill pins, defaults and planning |

Ashin's integration lane requires its own task and approved subset of these
paths. Preserve the archived research verbatim. Update internal package
dependencies in the package's lane. Dependencies that affect both packages,
change runtime/toolchain requirements, or require shared orchestration must go
through the shared change procedure. Edit each manifest and lockfile in its
package's lane. Ashin approves any new root manifest.

## Backend control and handoff

Ashin owns the backend backlog, reviews backend changes, and approves their
integration.

1. Record the task, exact backend paths and completion condition. Identify
   in-flight changes and keep one active writer for the task.
2. Use a separate `ashin/api/` branch. Product and integration tasks keep
   their own branches and scopes.
3. Record verification and outstanding work before integration. If another
   agent takes over the task, include the current diff and remaining checks
   in the handoff.

## Shared change procedure

1. Request the change in the handoff with task ID, exact paths, rationale,
   before/after contract or config example, affected consumers, compatibility
   and verification plan. Continue independent in-scope work.
2. Ashin approves the design and exact paths for the shared patch. Use a
   separate `ashin/integration/` branch and review the diff before it lands.
   Assign changes to product or backend files as separate tasks in their
   respective lanes.
3. Land the agreed contract/config first. Prefer additive fields. A breaking
   contract needs a version and consumer migration plan. Record the decision.
4. Update consumers in their respective lanes. Regenerate the web client and
   mocks in the product lane and update API behavior and conformance checks in
   the backend lane. Run shared examples and the live end-to-end journey
   before closing the work.

Use separate clones, or worktrees on the same machine. Use short-lived
`ashin/product/`, `ashin/api/`, and `ashin/integration/` branches. Integrate
one small slice at a time. Coordinate existing changes before transferring
a task to a different agent.

## Changelog handoff

Product and backend agents propose an **Unreleased** entry once the task is
complete. Include the task ID when available, the outcome and the verification
summary in the handoff. Ashin records the entry in the approved integration
task and confirms it before the feature author commits. Keep the changelog
change on the integration branch for lane checks and land it alongside the
completed work. The [commit rule](../AGENTS.md#commit-and-changelog-rule)
applies to all lanes. The ownership checker checks paths only.

## Local checks

Run from the repository root after Git initialization. The inventory is for
the staged initial tree and any subsequent index snapshot.

```sh
python3 scripts/check_ownership.py --inventory
python3 scripts/check_ownership.py --owner ashin-product --base main --worktree
python3 scripts/check_ownership.py --owner backend-api --base main --worktree
python3 scripts/check_ownership.py --owner ashin-integration --base main --head HEAD
```

The branch check inspects the net committed diff from the merge base of base
and head to head. Renames are treated as delete plus add, checking both paths.
With `--worktree`, it also checks each staged and unstaged diff and unignored
untracked paths in the current checkout. Inventory checks that each indexed
path maps to exactly one lane. Exit 0 passes, 1 reports violations or an empty
inventory, and 2 reports invalid arguments or Git errors. Use the intended
integration branch as the base and keep enough history for a merge base.

This is a path check. It cannot authenticate the lane, verify approvals,
inspect ignored files, detect an edit reverted within branch history, or
verify symlink targets or file contents. Review those in the diff. AGENTS.md
and worktrees guide or separate work. Neither creates per-path write access
controls. For actual write prevention, run each agent with a read-only
repository and Git metadata, writable mounts for approved paths, and separate
scratch space. Keep tools inside those restrictions and test a denied write.

## GitHub hosting

GitHub Actions runs the [Rekha CI and production workflows](../infra/rekha-production.md).
The production job requires CI for the selected commit and a separately
configured AWS Systems Manager deployment. Keep production credentials on EC2.

Configure protected main with required ownership, relevant package and contract
checks. Determine lanes from authenticated authors plus branch or trusted task
metadata. Evaluate a trusted base copy of the guard, review symlinks and
policy changes, and keep untrusted builds on least-privilege pull-request
workflows. If CODEOWNERS is configured, list Ashin as the sole code owner.
Require independent approval only where an eligible reviewer other than the
author is available. Local writes are governed by filesystem permissions.
Verify feature availability for the selected plan.
[Research and GitHub references](research/01-team-ownership.md#primary-sources)

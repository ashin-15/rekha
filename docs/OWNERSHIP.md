# File ownership

Every tracked file must match exactly one row below. Git tracks files, so
containers such as `apps/`, `services/`, `tests/`, `packages/` and `docs/`
derive their boundaries from the listed children. A subtree rule includes every
file beneath the named directory. Unlisted locations are denied by default.

| Lane | Sole writer | Exact allowlist | Examples |
| --- | --- | --- | --- |
| `ashin-product` | Ashin | `apps/web/**`, `fixtures/**`, `tests/e2e/**`, `docs/product/**`, `docs/demo/**` | Web manifest/lockfile, generated web client, synthetic corpus, browser journeys, evaluation report |
| `backend-api` | Theertha by default, or Ashin after handoff | `services/api/**`, `docs/backend/**` | API, worker, migrations, backend tests and `uv.lock` |
| `ashin-integration` | Ashin with Theertha's approval | `packages/contracts/**`, `.github/**`, `infra/**`, `scripts/**`, `docs/agent-prompts/**`, `docs/research/**` | OpenAPI, shared examples, CI, orchestration, ownership checker, prompts and research archive |
| `ashin-integration` | Ashin with Theertha's approval | `AGENTS.md`, `README.md`, `CHANGELOG.md`, `.gitignore`, `.env.example`, `skills-lock.json`, `docs/ARCHITECTURE.md`, `docs/BACKLOG.md`, `docs/DECISIONS.md`, `docs/OWNERSHIP.md`, `docs/REQUIREMENTS.md`, `docs/RESEARCH.md`, `docs/ROADMAP.md` | Shared project instructions, changelog, skill pins, defaults and planning |

Ashin's integration lane requires its own task and approved subset of these
paths. Preserve the archived research verbatim. Internal package dependency
updates belong to the package owner. Dependencies that affect both packages,
change runtime/toolchain requirements, or require shared orchestration must go
through the shared decision process. Each owner then edits their own manifests
and lockfiles. A root manifest requires an ownership decision before creation.

## Backend control and handoff

Ashin can review backend changes, approve their integration, and take over a
backend task. Theertha is the default backend writer and leads the backend
backlog. Both use the same `backend-api` path rules.

1. For a takeover, Ashin names the task, exact backend paths and completion
   condition. Theertha pauses backend edits and identifies in-flight changes
   that Ashin must preserve or work from. Keep one active backend writer.
2. Ashin uses a separate `ashin/api/` branch and the
   [Ashin backend prompt](agent-prompts/ashin-backend.md). Product and
   integration tasks keep their own branches and scopes. Theertha reviews
   Ashin's backend patch before integration.
3. Ashin records verification, outstanding work and handback. Theertha
   resumes backend writing after the handback or an explicit further assignment.

The checker validates backend paths. The handoff establishes who may use that
lane. If CI is configured later, require an approved handoff for an
authenticated Ashin `ashin/api/` change and independent review for both writers.

## Shared change procedure

1. Request the change in the handoff with task ID, exact paths, rationale,
   before/after contract or config example, affected consumers, compatibility
   and verification plan. Continue independent in-scope work.
2. Both developers agree on the design and approved paths. Ashin writes the
   shared patch on a separate `ashin/integration/` branch. Theertha reviews
   the actual diff before it lands. For an owned-file change, assign the
   owning developer a separate task instead.
3. Land the agreed contract/config first. Prefer additive fields. A breaking
   contract needs a version and consumer migration plan. Record the decision.
4. Owners update consumers in their own lanes. Ashin regenerates the web client
   and mocks, and the active backend writer updates API behavior and conformance checks.
   Run shared examples plus the real end-to-end journey before closing the work.

Use separate clones, or worktrees on the same machine. Use short-lived
`ashin/product/`, `theertha/api/` or `ashin/api/`, and `ashin/integration/` branches.
Review the diff together and integrate one small slice at a time. Reassignment
requires stopping writers, coordinating existing changes and reviewing updated
rules before resuming.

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

The `origin` remote uses GitHub. The repository has no tracked GitHub Actions
workflows. Remote branch protection settings have not been verified.

Configure protected main with no routine bypass,
one independent reviewer, and required ownership, relevant package and
contract checks. Determine lanes from authenticated authors plus branch or
trusted task metadata. Evaluate a trusted base copy of the guard, review
symlinks and policy changes, and keep untrusted builds on least-privilege
pull-request workflows. List both actual developers as reviewer candidates
in CODEOWNERS to avoid self-review deadlock. CODEOWNERS routes review and can
support required review, while protected checks can block merges. Local writes
are governed by filesystem permissions. Verify feature availability for the
selected plan.
[Research and GitHub references](research/01-team-ownership.md#primary-sources)

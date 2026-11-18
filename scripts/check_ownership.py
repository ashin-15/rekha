#!/usr/bin/env python3
"""Check one Aignite ownership lane or audit tracked path assignments."""

import argparse
import os
import subprocess

PREFIXES = {
    "ashin-product": ("apps/web/", "fixtures/", "tests/e2e/", "docs/product/", "docs/demo/"),
    "backend-api": ("services/api/", "docs/backend/"),
    "ashin-integration": ("packages/contracts/", ".github/", "infra/", "scripts/", "docs/agent-prompts/", "docs/research/"),
}
INTEGRATION_FILES = frozenset({
    ".env.example", ".gitignore", "AGENTS.md", "CHANGELOG.md", "README.md",
    "docs/ARCHITECTURE.md", "docs/BACKLOG.md", "docs/DECISIONS.md",
    "docs/OWNERSHIP.md", "docs/REQUIREMENTS.md", "docs/RESEARCH.md",
    "docs/ROADMAP.md", "skills-lock.json",
})


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def paths(*args: str) -> set[str]:
    return {os.fsdecode(item) for item in git(*args).split(b"\0") if item}


def owners(path: str) -> list[str]:
    matches = [lane for lane, prefixes in PREFIXES.items() if path.startswith(prefixes)]
    if path in INTEGRATION_FILES:
        matches.append("ashin-integration")
    return matches


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--owner", choices=PREFIXES)
    mode.add_argument("--inventory", action="store_true")
    parser.add_argument("--base", default="main", help="Base ref for merge-base comparison")
    parser.add_argument("--head", default="HEAD", help="Branch tip or commit to check")
    parser.add_argument("--worktree", action="store_true", help="Also check staged, unstaged and untracked paths")
    args = parser.parse_args()
    if args.worktree and (args.inventory or args.head != "HEAD"):
        parser.error("--worktree requires --owner and the default --head HEAD")

    try:
        os.chdir(os.fsdecode(git("rev-parse", "--show-toplevel").rstrip(b"\n")))
        if args.inventory:
            changed = paths("ls-files", "-z", "--cached")
            if not changed:
                parser.exit(1, "Ownership inventory failed. The Git index is empty.\n")
        else:
            base = git("rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}").strip().decode("ascii")
            head = git("rev-parse", "--verify", "--end-of-options", f"{args.head}^{{commit}}").strip().decode("ascii")
            merge_base = git("merge-base", base, head).strip().decode("ascii")
            diff = ("diff", "--name-only", "--no-renames", "--ignore-submodules=none", "-z")
            changed = paths(*diff, merge_base, head, "--")
            if args.worktree:
                changed |= paths(*diff, "--cached", "--")
                changed |= paths(*diff, "--")
                changed |= paths("ls-files", "-z", "--others", "--exclude-standard")
    except (OSError, subprocess.CalledProcessError) as error:
        parser.exit(2, f"Unable to read Git paths. {error}\n")

    violations = []
    for path in sorted(changed):
        assigned = owners(path)
        if len(assigned) != 1 or (args.owner and assigned[0] != args.owner):
            violations.append(f"  {path!r} ({', '.join(assigned) or 'unassigned'})")
    if violations:
        parser.exit(1, "Ownership check failed.\n" + "\n".join(violations) + "\n")
    print(f"Ownership check passed for {len(changed)} path(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

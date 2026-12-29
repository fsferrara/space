# Design

## Context

See proposal.md for motivation. The `space` CLI currently has two subcommands: `create` and `list`. These commands manage the space container level (the directory under the spaces root). The new worktree commands will manage the worktree level (the git worktrees within the space).

The tool is dependency-free (stdlib only), so the worktree management code must also be dependency-free. The tool uses `argparse` for the CLI and `pathlib` for path manipulation.

## Goals / Non-Goals

**Goals:**

- Provide a standardized way to manage worktrees within a space, so coding agents can create, list, remove, and clean worktrees.
- Keep the tool dependency-free (stdlib only), using `subprocess` to run git commands.
- Ensure the tool coexists with worktrees created by other tools, treating them as read-only context until the user explicitly manages them.

**Non-Goals:**

- Migrating, renaming, or removing pre-existing worktrees under the space (unless the user explicitly requests it via the worktree commands).
- Providing a GUI or interactive interface.
- Supporting git operations beyond worktree management (e.g., commit, push, pull).

## Decisions

### 1. Module structure: new `worktree.py` module

The worktree management code will live in a new module: `src/space/worktree.py`. This keeps the code organized and separate from the space lifecycle code.

Alternatives considered:
- Adding to the existing `src/space/space.py` — rejected: would mix concerns and make the module harder to navigate.
- Splitting into multiple modules (e.g., `worktree_add.py`, `worktree_list.py`) — rejected: overkill for four commands; a single module is simpler.

### 2. Git integration: use `subprocess` to run git commands

The tool will use `subprocess` to run git commands directly. This keeps the tool dependency-free and gives us full control over the git operations.

Alternatives considered:
- Using a git library (e.g., `gitpython`) — rejected: adds a runtime dependency, and the git operations we need are simple enough to run directly.

### 3. Default branch detection: use `git symbolic-ref refs/remotes/origin/HEAD`

The tool will use `git symbolic-ref refs/remotes/origin/HEAD` to detect the remote's default branch. This is the standard way to detect the default branch.

Alternatives considered:
- Look for a branch named `main` or `master` — rejected: assumes a naming convention that might not match the user's repo.
- Make it configurable (e.g., `--branch` option) — rejected: adds complexity; the remote default branch is the natural choice.

### 4. Worktree tracking: infer from git state

The tool will infer the worktree state from git. The space is just a container, and git manages the worktree metadata (via `.git` files pointing to the main repo).

Alternatives considered:
- Metadata file per worktree (e.g., `.space-worktree.yaml`) — rejected: adds complexity and requires a new file format.
- Track in the space's metadata (e.g., in `space.yaml`) — rejected: conflates space metadata with worktree metadata.

### 5. Output format: `<name> -> <branch> @ <commit>`

The `worktree-list` command will use the output format `<name> -> <branch> @ <commit>`, matching the example in the product guide.

Alternatives considered:
- `<name> (<branch>) @ <commit>` — rejected: less readable.
- `<name>: <branch> @ <commit>` — rejected: less readable.

## Risks / Trade-offs

- **[Git version compatibility]** → Different git versions might have different behavior. Mitigation: test against multiple git versions, or use the most common git commands.
- **[Remote default branch not set]** → Some repos might not have the remote default branch set. Mitigation: fall back to a default branch name (e.g., `main`), or fail with a clear error.
- **[Worktree state corruption]** → If the tool fails mid-operation, the worktree might be left in an inconsistent state. Mitigation: use atomic operations where possible, or provide a way to recover.
- **[Uncommitted changes]** → If the user has uncommitted changes, the tool might lose them. Mitigation: check for uncommitted changes before performing destructive operations, and abort if any are found.

## Migration Plan

None. Greenfield tool; no users, no data to migrate. Rollback is deleting the package.

## Open Questions

None.

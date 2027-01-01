# Design

## Context

The CLI currently supports `create`, `list`, and four `worktree-*` subcommands. This change adds `delete` and `version`, completing the subcommand set specified in the product guide. The existing codebase has a clean separation: `cli.py` handles argument parsing and dispatch, `space.py` handles space-level operations (create, list), and `worktree.py` handles worktree operations (add, list, remove, clean).

## Goals / Non-Goals

**Goals:**
- Implement `space delete` with gatekeeping to prevent accidental data loss
- Implement `space version` to report the CLI version from package metadata
- Follow existing conventions for error handling (one-line messages on stderr, non-zero exit codes)

**Non-Goals:**
- Changing the existing `create`, `list`, or `worktree-*` commands
- Adding new dependencies (git is already a requirement, importlib.metadata is stdlib)
- Supporting deletion of unmanaged directories (those without `space.yaml`)

## Decisions

### 1. Gate semantics: "unique" means "would be lost if deleted"

A worktree has "unique commits" when some commit reachable from its HEAD is not reachable from any branch, remote-tracking ref, or other worktree's HEAD. Deleting this worktree would orphan those commits (git GCs them eventually).

**Rationale**: This is the only reading that matches the gate's stated purpose — "ensure that important data is not lost inadvertently." The alternative reading ("HEAD is strictly ahead of base") has false positives: it flags commits that already exist safely in a branch, forcing users to reach for `--force` unnecessarily.

**Implementation**: For each worktree, check whether its HEAD has commits not reachable from any branch, remote, or other worktree. When the source repo is unreachable (the `.git` gitfile points at a nonexistent path), treat the commits as unique (safe-side default) rather than silently passing.

### 2. Teardown mechanism: git worktree remove per worktree, then rmtree

For each discovered worktree directory, run `git -C <wt> worktree remove [--force] <path>`. This removes the worktree directory and cleans up the git metadata (the `.git/worktrees/<name>` entry inside the source repo). Then rmtree the space directory (space.yaml, free-form files/folders, any leftovers).

**Rationale**: This properly cleans up git metadata when possible, and the fallback handles the source-repo-gone case. The alternative (rmtree the space directory without touching git metadata) is simpler but leaves the source repo's metadata in a stale state until pruned.

**Failure mode**: If the source repo is gone, `git worktree remove` fails because it can't reach the repo to update its metadata. Fallback: rmtree the worktree directory anyway; the source repo's metadata becomes orphaned (cleaned up later via `git worktree prune` when the source repo is accessed again).

### 3. --force flag: skips the gate, mirrors to git worktree remove --force

The `--force` flag on `space delete` skips the gate and proceeds with deletion regardless. When `--force` is passed, the command also passes `--force` to `git worktree remove`.

**Rationale**: The guide says `--force` "discards dirty work and unique detached commits." This means the gate is skipped, and the deletion proceeds regardless. When the user passes `--force`, they're saying "I know what I'm doing, delete it anyway."

**Implementation**: Pass `--force` to `git worktree remove` if and only if the user passed `--force` to `space delete`. When the gate passes (clean worktree), plain `git worktree remove` succeeds. When `--force` is passed (gate skipped, worktree might be dirty), `git worktree remove --force` succeeds.

### 4. Managed-only: delete requires space.yaml

The `space delete` command operates only on managed spaces (those containing `space.yaml`) and errors otherwise.

**Rationale**: This matches the tool's own vocabulary: `list` distinguishes managed vs unmanaged, and "space" as a concept is the managed directory. An unmanaged directory isn't a space, it's just a folder under the root. Users can `rm -rf` an unmanaged directory directly if they really mean it; the CLI's job is tearing down spaces.

## Risks / Trade-offs

**Risk**: The gate might have false positives (flagging commits that are safely in a branch).  
**Mitigation**: The gate uses the "would be lost" semantics, which is precise. If a commit is in a branch, it's not flagged as unique.

**Risk**: The teardown might fail if the source repo is gone.  
**Mitigation**: The fallback (rmtree the worktree directory) handles this case. The source repo's metadata becomes orphaned but is cleaned up later via `git worktree prune`.

**Risk**: Users might accidentally delete a space with unique commits.  
**Mitigation**: The gate checks for unique commits and aborts unless `--force` is provided. This forces users to explicitly acknowledge the risk.
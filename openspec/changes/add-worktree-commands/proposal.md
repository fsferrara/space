# Proposal

## Why

Coding agents need to work with multiple repositories simultaneously, and git worktrees provide the isolation mechanism. However, there's no standardized way to manage worktrees within a space. The `space` CLI needs worktree management commands so agents can create, list, remove, and clean worktrees within a space, keeping the workspace structure agent-agnostic and tool-agnostic.

## What Changes

- Add `space worktree-add SPACE --source-repo PATH [--name NAME]`: create a worktree from a source repo, parked in a detached state pointing to the latest commit of the default branch. The worktree is added as a first-level subdirectory under the space directory.
- Add `space worktree-list SPACE`: list all worktrees in a space, showing branch and commit info (e.g., `my-worktree -> main @ abc123`).
- Add `space worktree-remove SPACE --worktree PATH`: remove a worktree from a space, deleting the worktree directory and cleaning up git's internal tracking.
- Add `space worktree-clean SPACE --worktree PATH [--prune-branches]`: tidy up a worktree, resetting it to its freshly created state. Checks for uncommitted changes and aborts if any are found. Optionally prunes branches after verifying every commit is in the base.

## Capabilities

### New Capabilities

- `worktree-lifecycle`: worktree management within a space: adding, listing, removing, and cleaning worktrees. This capability defines how worktrees are created, discovered, and identified under a space, and the operations that can be performed on them.

### Modified Capabilities

None. This change introduces a new capability; no existing specs are modified.

## Impact

- New code: worktree management commands in the `space` CLI, including a new module for worktree operations.
- New dependency: git (already a requirement of the tool, but now the CLI executes git commands directly).
- No changes to existing files except the CLI entry point and the addition of a new worktree module.
- Behavior on the user's existing worktrees: the tool must coexist with worktrees created by other tools, treating them as read-only context until the user explicitly manages them.

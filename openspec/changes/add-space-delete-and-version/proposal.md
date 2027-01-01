# Proposal

## Why

The product guide specifies `space delete` and `space version`, but neither is implemented. The CLI currently supports only `create`, `list`, and the four `worktree-*` subcommands. Users need a way to tear down spaces safely (with gatekeeping against data loss) and to query the CLI version.

## What Changes

- Add `space delete SPACE [--force]`: tear a space down by removing its worktrees (via `git worktree remove`, with a fallback to recursive deletion when the source repo is unreachable), then removing the space directory (including `space.yaml` and all free-form files/folders). Before deletion, a gatekeeping process checks for dirty worktrees and unique detached commits; if either is found, the deletion aborts unless `--force` is provided. The command operates only on managed spaces (those containing `space.yaml`) and errors otherwise.
- Add `space version`: print the CLI version, read from the package metadata.

## Capabilities

### New Capabilities

None. Both commands extend the existing `space-lifecycle` capability.

### Modified Capabilities

- `space-lifecycle`: add requirements for space teardown (`delete` subcommand with gatekeeping and `--force` flag) and version reporting (`version` subcommand). The existing requirements (spaces root resolution, name validation, creation, listing) are unchanged.

## Impact

- New code: `delete` and `version` subcommands in the CLI entry point, and space teardown operations in the space module.
- No new dependencies: the teardown uses `git` (already a requirement) and the version command uses `importlib.metadata` (stdlib).
- Behavior on existing spaces: the teardown command must safely remove worktrees and free-form content without losing committed work, and must refuse to operate on unmanaged directories.
# worktree-lifecycle Specification

## Purpose

Worktree management within a space: adding, listing, removing, and cleaning worktrees. This capability defines how worktrees are created, discovered, and identified under a space, and the operations that can be performed on them.

## Requirements

### Requirement: Worktree addition

The `space worktree-add` command SHALL create a worktree from a source repository, parked in a detached state pointing to the latest commit of the default branch. The worktree SHALL be added as a first-level subdirectory under the space directory.

#### Scenario: Successful worktree addition

- **WHEN** the user runs `space worktree-add my-space --source-repo /path/to/repo`
- **THEN** the CLI SHALL create a worktree at `$SPACES_ROOT/my-space/repo` (using the source repo's basename as the default name)

#### Scenario: Custom worktree name

- **WHEN** the user runs `space worktree-add my-space --source-repo /path/to/repo --name my-worktree`
- **THEN** the CLI SHALL create a worktree at `$SPACES_ROOT/my-space/my-worktree`

#### Scenario: Invalid source repository

- **WHEN** the user runs `space worktree-add my-space --source-repo /nonexistent`
- **THEN** the CLI SHALL fail with an error and SHALL NOT create anything

#### Scenario: Name collision

- **WHEN** the user runs `space worktree-add my-space --source-repo /path/to/repo` and a directory named `repo` already exists under the space
- **THEN** the CLI SHALL fail with an error and SHALL NOT modify the existing directory

### Requirement: Worktree listing

The `space worktree-list` command SHALL list all worktrees in a space, showing branch and commit info.

#### Scenario: List worktrees in a space

- **WHEN** the user runs `space worktree-list my-space`
- **THEN** the CLI SHALL list each worktree directory under the space, showing its branch and commit info (e.g., `my-worktree -> main @ abc123`)

#### Scenario: List worktrees in an empty space

- **WHEN** the user runs `space worktree-list my-space` and the space contains no worktrees
- **THEN** the CLI SHALL succeed and list no worktrees

#### Scenario: Detached worktree

- **WHEN** the user runs `space worktree-list my-space` and a worktree is in a detached state
- **THEN** the CLI SHALL show `(detached)` as the branch (e.g., `my-worktree -> (detached) @ abc123`)

### Requirement: Worktree removal

The `space worktree-remove` command SHALL remove a worktree from a space, deleting the worktree directory and cleaning up git's internal tracking. The `--worktree` argument SHALL accept either an absolute path or a worktree name; a name SHALL be resolved against the space directory (`$SPACES_ROOT/<space>/<name>`).

#### Scenario: Successful worktree removal

- **WHEN** the user runs `space worktree-remove my-space --worktree /path/to/my-space/my-worktree`
- **THEN** the CLI SHALL run `git worktree remove` to delete the worktree and clean up git's metadata

#### Scenario: Remove a worktree by name

- **WHEN** the user runs `space worktree-remove my-space --worktree my-worktree`
- **THEN** the CLI SHALL resolve the name to `$SPACES_ROOT/my-space/my-worktree` and remove that worktree

#### Scenario: Remove a non-existent worktree

- **WHEN** the user runs `space worktree-remove my-space --worktree /nonexistent`
- **THEN** the CLI SHALL fail with an error and SHALL NOT modify anything

### Requirement: Worktree cleaning

The `space worktree-clean` command SHALL tidy up a worktree, resetting it to its freshly created state. It SHALL check for uncommitted changes and abort if any are found. Optionally, it SHALL prune branches after verifying every commit is in the base.

#### Scenario: Successful worktree cleaning

- **WHEN** the user runs `space worktree-clean my-space --worktree /path/to/my-space/my-worktree`
- **THEN** the CLI SHALL reset the worktree to a detached state pointing to the latest commit of the default branch

#### Scenario: Abort due to uncommitted changes

- **WHEN** the user runs `space worktree-clean my-space --worktree /path/to/my-space/my-worktree` and the worktree has uncommitted changes
- **THEN** the CLI SHALL abort the cleanup and SHALL NOT modify the worktree

#### Scenario: Prune branches

- **WHEN** the user runs `space worktree-clean my-space --worktree /path/to/my-space/my-worktree --prune-branches`
- **THEN** the CLI SHALL prune branches after verifying every commit is in the base

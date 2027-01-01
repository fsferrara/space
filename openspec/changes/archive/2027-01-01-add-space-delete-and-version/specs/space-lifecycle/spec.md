# Spec Delta

## ADDED Requirements

### Requirement: Space deletion

The `space delete` command SHALL tear a space down by removing its worktrees and then the space directory. Before deletion, the command SHALL check for dirty worktrees (uncommitted changes) and unique detached commits (commits not reachable from any branch, remote-tracking ref, or other worktree's HEAD). If either is found, the deletion SHALL abort unless `--force` is provided. The command SHALL operate only on managed spaces (those containing `space.yaml`) and SHALL error otherwise.

#### Scenario: Delete a clean space

- **WHEN** the user runs `space delete my-space` and the space contains only a clean worktree and `space.yaml`
- **THEN** the CLI SHALL remove the worktree (via `git worktree remove`), then remove the space directory (including `space.yaml` and any free-form files/folders)

#### Scenario: Delete with dirty worktree aborts

- **WHEN** the user runs `space delete my-space` and the space contains a worktree with uncommitted changes
- **THEN** the CLI SHALL abort with an error message describing the dirty worktree, without removing anything

#### Scenario: Delete with unique commits aborts

- **WHEN** the user runs `space delete my-space` and the space contains a worktree with commits not reachable from any branch, remote, or other worktree
- **THEN** the CLI SHALL abort with an error message describing the unique commits, without removing anything

#### Scenario: Delete with --force skips gate

- **WHEN** the user runs `space delete my-space --force` and the space contains a dirty worktree or unique commits
- **THEN** the CLI SHALL skip the gate and proceed with deletion, passing `--force` to `git worktree remove`

#### Scenario: Delete unmanaged directory errors

- **WHEN** the user runs `space delete my-dir` and `my-dir` does not contain `space.yaml`
- **THEN** the CLI SHALL error with a message indicating the directory is not a managed space, without removing anything

#### Scenario: Delete when source repo is gone

- **WHEN** the user runs `space delete my-space` and the space contains a worktree whose `.git` file points to a nonexistent source repo
- **THEN** the CLI SHALL fall back to recursive deletion of the worktree directory, then remove the space directory

### Requirement: Version reporting

The `space version` command SHALL print the CLI version, read from the package metadata.

#### Scenario: Version command

- **WHEN** the user runs `space version`
- **THEN** the CLI SHALL print the version string (e.g., `0.1.0`) read from the package metadata
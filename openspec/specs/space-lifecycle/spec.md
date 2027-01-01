# space-lifecycle Specification

## Purpose

Defines how spaces are created, discovered, and identified under the spaces root: the spaces root resolution order, space name validation, and the `space.yaml` marker file that makes a directory a managed space.

## Requirements

### Requirement: Spaces root resolution

The CLI SHALL resolve the spaces root directory in this order of precedence: the `--spaces-root` option of the invoked command, the `SPACES_ROOT` environment variable, then the default `~/workspace/spaces`.

#### Scenario: Option takes precedence

- **WHEN** the user runs any subcommand with `--spaces-root /tmp/roots`
- **THEN** the CLI SHALL read and write space directories under `/tmp/roots`

#### Scenario: Environment variable fallback

- **WHEN** `SPACES_ROOT` is set to `/tmp/env-roots` and no `--spaces-root` option is given
- **THEN** the CLI SHALL use `/tmp/env-roots` as the spaces root

#### Scenario: Default when nothing is set

- **WHEN** neither `--spaces-root` nor `SPACES_ROOT` is set
- **THEN** the CLI SHALL use `~/workspace/spaces` as the spaces root

### Requirement: Space name validation

The `space create` command SHALL accept a space name matching `^[A-Za-z0-9][A-Za-z0-9_-]*$` and SHALL reject any other name with a validation error. Whitespace, path separators, and names that do not start with an alphanumeric character are invalid.

#### Scenario: Valid name accepted

- **WHEN** the user runs `space create feature-auth`
- **THEN** the CLI SHALL accept `feature-auth` as a space name

#### Scenario: Invalid name rejected

- **WHEN** the user runs `space create` with a name containing whitespace, a path separator, or a leading hyphen
- **THEN** the CLI SHALL reject the name with a validation error describing the allowed pattern

### Requirement: Space creation

The `space create` command SHALL create a new space as a directory named after the space under the spaces root, containing a `space.yaml` metadata file. The metadata file SHALL start with the line `space: <space>`, where `<space>` is the space name. The command SHALL fail without creating anything if the target directory already exists or the spaces root cannot be created.

#### Scenario: Successful creation

- **WHEN** the user runs `space create my-space` and no directory named `my-space` exists under the spaces root
- **THEN** the CLI SHALL create `<spaces-root>/my-space/` containing a `space.yaml` file whose first line is `space: my-space`

#### Scenario: Creation is idempotent-safe

- **WHEN** the user runs `space create my-space` and `<spaces-root>/my-space` already exists
- **THEN** the CLI SHALL fail with an error and SHALL NOT modify the existing directory or its metadata file

### Requirement: Space listing

The `space list` command SHALL list every direct child directory of the spaces root as a space, SHALL identify each space as managed (contains a `space.yaml` file) or unmanaged (does not), and SHALL ignore files and hidden directories (names starting with `.`).

#### Scenario: Mixed managed and unmanaged directories

- **WHEN** the spaces root contains one directory with a `space.yaml` file and one directory without
- **THEN** the output SHALL list both directories, each labeled as managed or unmanaged

#### Scenario: Missing spaces root

- **WHEN** the spaces root directory does not exist
- **THEN** the command SHALL succeed and list no spaces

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

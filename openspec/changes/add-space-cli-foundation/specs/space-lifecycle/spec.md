# Spec Delta: space-lifecycle

## Purpose

Defines how spaces are created, discovered, and identified under the spaces root: the spaces root resolution order, space name validation, and the `space.yaml` marker file that makes a directory a managed space.

## ADDED Requirements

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

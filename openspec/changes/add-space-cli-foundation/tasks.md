# Tasks

## 1. Project scaffolding

- [x] 1.1 Initialize the uv project with `pyproject.toml` declaring the `space` console entry point and the module layout from design.md (`src/space/` with `cli.py`, `paths.py`, `space.py`); verify with `uv run space --help` printing the usage header and the subcommand list.
- [x] 1.2 Configure pytest as a dev dependency with a `tests/` directory; verify `uv run pytest` runs successfully.

## 2. Spaces root resolution

- [x] 2.1 Implement shared spaces root resolution in `paths.py` with the precedence order `--spaces-root` option, `SPACES_ROOT` environment variable, default `~/workspace/spaces`; verify with unit tests covering all three precedence levels (option wins, env fallback, default).

## 3. Space create

- [ ] 3.1 Implement space name validation (`^[A-Za-z0-9][A-Za-z0-9_-]*$`) with a one-line validation error naming the allowed pattern; verify with unit tests for a valid name and for names with whitespace, path separators, and a leading hyphen.
- [ ] 3.2 Implement `space create` logic: create the space directory under the resolved spaces root and write `space.yaml` with `space: <name>` as its first line; fail with an error and modify nothing if the target directory already exists; verify with unit tests covering the spec scenarios (successful creation, existing directory).

## 4. Space list

- [ ] 4.1 Implement `space list` logic: list direct child directories of the spaces root sorted alphabetically, labeled `<name> (managed)` or `<name> (unmanaged)`, ignoring files and hidden directories; a missing spaces root lists nothing and succeeds; verify with unit tests covering the spec scenarios (mixed managed/unmanaged, missing root).

## 5. Integration verification

- [ ] 5.1 Run an end-to-end check in a throwaway directory passed via `--spaces-root`: create two spaces, list them, confirm the labels and metadata file contents; confirm the real `~/workspace/spaces` is untouched (no writes outside the throwaway root).

## Workflow follow-up

- Review the change with the user, then archive it with `openspec archive add-space-cli-foundation`.

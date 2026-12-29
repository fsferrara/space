# space

Workspace spaces organizer. A small CLI that creates and lists isolated
"spaces" for coding agents. Each space is a named directory under a *spaces
root* that holds a `space.yaml` metadata file.

Runtime dependencies: none (Python standard library only).

## Requirements

- Python 3.11 or newer
- [uv](https://docs.astral.sh/uv/) for managing the project and its virtualenv

## Try it

Run the CLI directly from the repo with `uv run`:

```sh
uv run space --help
```

To try the full flow without touching your real `~/workspace/spaces`, use a
throwaway root:

```sh
DEMO=$(mktemp -d)

uv run space --spaces-root "$DEMO" create my-space
# /tmp/.../my-space

uv run space --spaces-root "$DEMO" list
# my-space (managed)

cat "$DEMO/my-space/space.yaml"
# space: my-space

rm -rf "$DEMO"
```

## Spaces root resolution

The spaces root is resolved in this order of precedence:

1. the `--spaces-root` option, if given
2. the `SPACES_ROOT` environment variable, if set
3. the default `~/workspace/spaces`

## Commands

### `space create NAME`

Create a space directory `<spaces-root>/NAME/` and write a `space.yaml`
metadata file whose first line is `space: NAME`.

The command fails with an error and changes nothing if the target directory
already exists.

```sh
uv run space --spaces-root "$DEMO" create feature-auth
# /tmp/.../feature-auth
```

A space name must match `^[A-Za-z0-9][A-Za-z0-9_-]*$`. Whitespace, path
separators, and a leading hyphen or underscore are rejected.

### `space list`

List the direct child directories of the spaces root, sorted alphabetically.
Each is labeled `(managed)` if it contains a `space.yaml` file, or
`(unmanaged)` if it does not. Files and hidden directories (names starting
with `.`) are ignored.

```sh
uv run space --spaces-root "$DEMO" list
# alpha (managed)
# feature-auth (managed)
# old-notes (unmanaged)
```

A missing spaces root is not an error: it lists nothing and succeeds.

## Running the tests

pytest is the only dev dependency:

```sh
uv run pytest
```

All filesystem tests run against temporary directories (`tmp_path`). They
never read from or write to the real `~/workspace/spaces`.

## Project layout

```
space/
├── pyproject.toml        # uv project, console script "space"
├── src/space/
│   ├── __init__.py
│   ├── cli.py            # argparse setup, subcommand dispatch
│   ├── paths.py          # spaces root resolution
│   └── space.py          # create/list operations, space.yaml handling
└── tests/
```

# space

Workspace spaces organizer. A small CLI that manages isolated "spaces" for
coding agents. Each space is a named directory under a *spaces root* that
holds a `space.yaml` metadata file; git worktrees from source repositories are
added inside a space as first-level subdirectories, so multiple repositories
can be worked on side by side in one isolated folder.

Runtime dependencies: none (Python standard library only). Git must be on
`PATH` — the worktree commands run git directly.

## Requirements

- Python 3.11 or newer
- [uv](https://docs.astral.sh/uv/) for managing the project and its virtualenv
- `git`

## Install

Install the CLI as a standalone tool with uv:

```sh
uv tool install .
```

uv places the `space` executable in its tool bin directory (`~/.local/bin` on
macOS and Linux), which is on your `PATH`. After changing the code, re-run the
install command to pick up the updates.

If you'd rather not install, run the CLI directly from a checkout with
`uv run` — see [Running without installing](#running-without-installing).

## Try it

```sh
space --help
```

To try the full flow without touching your real `~/workspace/spaces`, use a
throwaway root:

```sh
DEMO=$(mktemp -d)

# A source repository with one commit on its default branch.
git init -b main "$DEMO/source"
git -C "$DEMO/source" config user.email demo@example.com
git -C "$DEMO/source" config user.name Demo
echo hello > "$DEMO/source/hello.txt"
git -C "$DEMO/source" add hello.txt
git -C "$DEMO/source" commit -m initial --no-gpg-sign

# Create a space, then add the repository as a worktree inside it.
space --spaces-root "$DEMO" create my-space
space --spaces-root "$DEMO" worktree-add my-space --source-repo "$DEMO/source"
# $DEMO/my-space/source

# List the worktrees in the space: <name> -> <branch> @ <commit>.
space --spaces-root "$DEMO" worktree-list my-space
# source -> (detached) @ <commit>

# Tidy the worktree up: reset it to its freshly created state.
space --spaces-root "$DEMO" worktree-clean my-space --worktree "$DEMO/my-space/source"

# Remove the worktree from the space.
space --spaces-root "$DEMO" worktree-remove my-space --worktree "$DEMO/my-space/source"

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
space --spaces-root "$DEMO" create feature-auth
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
space --spaces-root "$DEMO" list
# alpha (managed)
# feature-auth (managed)
# old-notes (unmanaged)
```

A missing spaces root is not an error: it lists nothing and succeeds.

### `space worktree-add SPACE --source-repo PATH [--name NAME]`

Add a repository worktree to an existing space. The worktree is created at
`<spaces-root>/<space>/<name>`, where `<name>` defaults to the source repo's
basename (a trailing `.git` is stripped). The worktree is parked in a
detached state pointing to the latest commit of the source repo's default
branch.

The default branch is detected via `git symbolic-ref
refs/remotes/origin/HEAD`. When the source repo has no remote default branch
set, detection falls back to a local `main`, then `master`, branch; if
neither exists, the command fails with an error.

```sh
space --spaces-root "$DEMO" worktree-add my-space --source-repo "$DEMO/source"
# $DEMO/my-space/source

space --spaces-root "$DEMO" worktree-add my-space --source-repo "$DEMO/source" --name trunk
# $DEMO/my-space/trunk
```

The command fails with an error and changes nothing if the source repo is
invalid (not a directory, or not a git repository) or the target directory
already exists.

### `space worktree-list SPACE`

List all worktrees in a space, one line each, in the format
`<name> -> <branch> @ <commit>`. A worktree in a detached state shows
`(detached)` as its branch.

```sh
space --spaces-root "$DEMO" worktree-list my-space
# source -> (detached) @ abc1234
# trunk -> feature @ def5678
```

A space with no worktrees succeeds and lists nothing.

### `space worktree-remove SPACE --worktree PATH`

Remove a worktree from a space: deletes the worktree directory and cleans up
git's internal tracking (runs `git worktree remove`). The command does not
force: a worktree with uncommitted changes is refused.

`--worktree` accepts either an absolute path or a worktree name. A name is
resolved against the space directory (`<spaces-root>/<space>/<name>`), since
worktrees live as first-level subdirectories of a space.

```sh
space --spaces-root "$DEMO" worktree-remove my-space --worktree "$DEMO/my-space/source"
space --spaces-root "$DEMO" worktree-remove my-space --worktree source
```

The command fails with an error and changes nothing if the worktree does not
exist or is not inside the space.

### `space worktree-clean SPACE --worktree PATH [--prune-branches]`

Tidy up an existing worktree, resetting it to its freshly created state: a
detached HEAD pointing to the latest commit of the default branch. It does
not remove the worktree.

The command aborts with an error and changes nothing if the worktree has
uncommitted changes.

With `--prune-branches`, it additionally deletes local branches after
verifying every commit is in the base (the default branch's latest commit):
branches whose tip is fully contained in the base are deleted; branches with
commits not in the base are kept. The default branch itself is never deleted.

`--worktree` accepts either an absolute path or a worktree name. A name is
resolved against the space directory (`<spaces-root>/<space>/<name>`).

```sh
space --spaces-root "$DEMO" worktree-clean my-space --worktree "$DEMO/my-space/source"
space --spaces-root "$DEMO" worktree-clean my-space --worktree source
space --spaces-root "$DEMO" worktree-clean my-space --worktree "$DEMO/my-space/source" --prune-branches
```

## Running without installing

If you'd rather not install the tool, run it directly from a checkout with
uv:

```sh
uv run space --help
```

Every command in this README works the same way prefixed with `uv run`
(e.g. `uv run space --spaces-root "$DEMO" create my-space`).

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
│   ├── space.py          # create/list operations, space.yaml handling
│   └── worktree.py       # worktree management (add/list/remove/clean)
└── tests/
```
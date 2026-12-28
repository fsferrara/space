# Proposal

## Why

Teams run multiple coding agents on the same repositories, and each agent needs an isolated, clearly named checkout to work in. Git worktrees solve the isolation, but nothing standardizes where they live or how agents discover them. A `space` CLI formalizes this: a spaces root directory holding one folder per "space", each space a place to park repository worktrees, with a metadata file that makes the structure agent-agnostic and tool-agnostic.

## What Changes

- Add a new Python CLI package, `space`, managed with uv, using stdlib `argparse` (no third-party runtime dependencies).
- Implement the shared CLI surface: a `--spaces-root` option on every subcommand, resolved in this order: explicit option, `$SPACES_ROOT` environment variable, default `~/workspace/spaces`.
- Implement `space create SPACE`: validate the space name against `^[A-Za-z0-9][A-Za-z0-9_-]*$`, create the space directory under the spaces root, and write a `space.yaml` metadata file (starting with `space: <name>`) that marks the directory as a managed space.
- Implement `space list`: list the entries of the spaces root, showing managed spaces (directories containing `space.yaml`) and marking unmanaged directories (those without `space.yaml`) so pre-existing ad-hoc folders stay visible.
- Defer to later changes: `space delete`, the `worktree-*` subcommands, and `space version`.

## Capabilities

### New Capabilities

- `space-lifecycle`: creating, listing, and (in future changes) deleting spaces: the spaces root layout, space name validation, and the `space.yaml` marker file that identifies a managed space.

### Modified Capabilities

None. This is the first change; no specs exist yet.

## Impact

- New code: a `space` Python package with a console entry point, plus tests.
- New dependency surface: Python 3.11+ (stdlib only); `git` remains an external requirement of the tool, untouched by this change.
- No changes to existing files except the repo's own metadata (README will eventually document the CLI; not required here).
- Behavior on the user's existing `~/workspace/spaces` directory: unmanaged directories are treated as read-only context by `list`; nothing in this change removes or modifies them.

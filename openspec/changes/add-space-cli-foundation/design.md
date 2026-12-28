# Design

## Context

See proposal.md for motivation. The repo is greenfield: no code exists yet. The tool will run on macOS (zsh) first, but the design must not assume OS-specific behavior beyond what Python's stdlib provides. The user already has an ad-hoc `~/workspace/spaces` directory with unmanaged folders; the tool must coexist with it without modifying it.

## Goals / Non-Goals

**Goals:**

- A single `space` executable invokable by any coding agent, with stable, documented behavior.
- All subcommands share one option parser family: global `--spaces-root` plus per-subcommand options.
- Behavior defined by the spec delta in `specs/space-lifecycle/spec.md`; this change implements `create` and `list` only.

**Non-Goals:**

- `worktree-*` subcommands, `delete`, and `version` (later changes).
- Parsing or validating space metadata beyond the `space:` line (the `space.yaml` schema is deliberately open).
- Migrating, renaming, or removing pre-existing unmanaged directories under the spaces root.

## Decisions

### 1. Python 3.11+ with stdlib only, managed by uv

Runtime dependencies stay at zero: `argparse`, `os`, `pathlib` cover everything this change needs. `uv` manages the project and the virtualenv; `pyproject.toml` declares a console entry point `space`.
Alternatives considered: Go (single binary, but toolchain not installed; revisit if distribution becomes a requirement), TypeScript/Deno (packaging friction), Bash (git-safety logic too error-prone).

### 2. Layout: one package, three modules

```
space/
├── pyproject.toml        # uv project, console script "space"
├── src/space/
│   ├── __init__.py
│   ├── cli.py            # argparse setup, subcommand dispatch
│   ├── paths.py          # spaces root resolution (--spaces-root > $SPACES_ROOT > ~/workspace/spaces)
│   └── space.py          # create/list operations, space.yaml handling
└── tests/
```

Rationale: small enough that a flat module per concern keeps the code navigable without a framework. `paths.py` isolates the one piece of global state (root resolution) so every subcommand reuses it.

### 3. space.yaml is written, never parsed

`create` writes the file with `space: <name>` as its first line. `list` only checks that the file exists to label a directory managed or unmanaged. The spec says the file may contain arbitrary metadata, so the tool must not assume a schema — reading it back is unnecessary until a subcommand needs metadata (e.g., a description).
Alternative considered: a YAML parser (e.g., PyYAML) — rejected: adds a runtime dependency for zero current behavior.

### 4. Error and output conventions

- Errors go to stderr; the process exits non-zero. No stack traces for expected failures (invalid name, existing space, missing root): one-line message plus the allowed pattern or path.
- `list` prints one line per direct child directory of the spaces root, sorted alphabetically: `<name> (managed)` or `<name> (unmanaged)`. Files and hidden directories (names starting with `.`) are ignored. A missing spaces root is not an error: it lists nothing.

### 5. Tests with pytest as a dev dependency

Runtime stays dependency-free; tests may use pytest. Each spec scenario maps to one or more test cases; filesystem behavior is tested against temporary directories via `tmp_path`, never against the real `~/workspace/spaces`.

## Risks / Trade-offs

- [Python startup latency (~30–50 ms) on every invocation] → Acceptable for an agent-invoked CLI; if it ever matters, the logic can be ported to a compiled language without changing behavior.
- [Unmanaged directories in the spaces root have no metadata] → `list` labels them `unmanaged` so they stay visible; a future `delete` change must decide whether to refuse deleting them.
- [Symlinks under the spaces root] → Treated as ordinary directory entries by `list`; no special handling in this change.

## Migration Plan

None. Greenfield tool; no users, no data to migrate. Rollback is deleting the package.

## Open Questions

- Should `list` eventually support a machine-readable output (e.g., `--json`) for agents? Defer until a consumer asks for it.
- Should `create` accept extra metadata (e.g., `--description`) to write into `space.yaml`? Defer; the file format is open by design.

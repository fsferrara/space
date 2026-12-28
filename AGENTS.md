# AGENTS.md

## Project

`space` is a Python CLI that organizes git worktrees into isolated folders called "spaces". The repo is currently **greenfield**: no code exists yet (no `pyproject.toml`, no `src/`). The CLI contract is defined in `docs/product-guide.md` and implemented via OpenSpec changes under `openspec/changes/`.

## Toolchain and constraints

- Python 3.11+, **stdlib only** (no third-party runtime dependencies; `argparse`, `os`, `pathlib`).
- Project is managed with **uv** (`uv run ...`); `pyproject.toml` declares a console entry point `space`.
- pytest is the only dev dependency.
- Planned module layout (per `openspec/changes/add-space-cli-foundation/design.md`):
  - `src/space/cli.py` — argparse setup, subcommand dispatch
  - `src/space/paths.py` — spaces root resolution
  - `src/space/space.py` — create/list operations, `space.yaml` handling
  - `tests/` — pytest tests

## Behavioral rules an agent must not guess wrong

- Spaces root resolution precedence: `--spaces-root` option > `$SPACES_ROOT` env var > default `~/workspace/spaces`.
- Space name validation: `^[A-Za-z0-9][A-Za-z0-9_-]*$`.
- `space.yaml` is **written, never parsed**: `create` writes it with `space: <name>` as first line; `list` only checks file existence to label directories. No YAML parser — the schema is deliberately open.
- Error conventions: expected failures (invalid name, existing space, missing root) produce a one-line message on stderr and a non-zero exit. No stack traces.
- `list` output: one line per direct child directory, sorted alphabetically, labeled `<name> (managed)` or `<name> (unmanaged)`. Files and hidden directories (`.` prefix) are ignored. A missing spaces root lists nothing and succeeds.
- **Never test against the real `~/workspace/spaces`** — it contains the user's ad-hoc unmanaged directories. All filesystem tests must use `tmp_path` / throwaway roots. Unmanaged directories are read-only context: nothing may modify or remove them.

## OpenSpec workflow

- `openspec/specs/` holds current behavior specs (currently empty); `openspec/changes/<name>/` holds planned changes (proposal.md, design.md, tasks.md, specs/ delta).
- Active change: `add-space-cli-foundation` (implements `create` and `list` only; `delete`, `worktree-*`, `version` are deferred).
- Workflow order: explore (optional) → propose → apply → verify (optional) → archive (`openspec archive <name>`).
- OpenSpec skills for agents are vendored in `.agents/skills/` (shared with Claude and Codex via `.openspec-target`); keep them in sync with any workflow changes.

## Conventions

- Commit messages follow Conventional Commits: `feat:`, `docs:`, `chore:`, with optional scope (e.g. `docs(spec): space-lifecycle`).
- `.venv/` and `.pytest_cache/` are gitignored — do not commit them.
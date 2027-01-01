# Tasks

## 1. Version command

- [x] 1.1 Add `version` subcommand to the CLI parser in `cli.py`
- [x] 1.2 Implement the `version` command handler in `cli.py` using `importlib.metadata.version("space")`
- [x] 1.3 Add unit tests for the `version` command in `tests/test_cli.py`

## 2. Delete command - gate checking

- [x] 2.1 Implement the gate checking logic in `space.py` (check for dirty worktrees and unique commits)
- [x] 2.2 Add helper functions to check for unique commits (not reachable from any branch, remote, or other worktree)
- [x] 2.3 Add unit tests for the gate checking logic in `tests/test_space.py`

## 3. Delete command - teardown mechanism

- [x] 3.1 Implement the teardown mechanism in `space.py` (git worktree remove per worktree, then rmtree)
- [x] 3.2 Add fallback logic for when the source repo is gone (rmtree the worktree directory)
- [x] 3.3 Add unit tests for the teardown mechanism in `tests/test_space.py`

## 4. Delete command - CLI integration

- [x] 4.1 Add `delete` subcommand to the CLI parser in `cli.py`
- [x] 4.2 Implement the `delete` command handler in `cli.py` (calls the gate checking and teardown logic)
- [x] 4.3 Add integration tests for the `delete` command in `tests/test_cli.py`

## 5. Delete command - error handling

- [x] 5.1 Implement error handling for unmanaged directories (error if no `space.yaml`)
- [x] 5.2 Add unit tests for error handling in `tests/test_space.py`

## 6. Integration testing

- [x] 6.1 Add integration tests for the `delete` command (end-to-end tests)
- [x] 6.2 Verify the `delete` command works with `--force` flag
- [x] 6.3 Verify the `delete` command aborts when gate is triggered
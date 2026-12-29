# Tasks

## 1. Setup

- [x] 1.1 Create new module `src/space/worktree.py` and verify the module is importable
- [x] 1.2 Add worktree subcommands to the CLI parser in `src/space/cli.py` and verify the commands appear in `--help`

## 2. Worktree addition

- [x] 2.1 Implement default branch detection (via `git symbolic-ref refs/remotes/origin/HEAD`) and verify the detection works for repos with and without a remote default branch
- [x] 2.2 Implement the `worktree-add` command (create a worktree from a source repo, parked in a detached state) and verify the command runs successfully
- [x] 2.3 Add tests for `worktree-add`: successful addition, custom name, invalid source repo, name collision

## 3. Worktree listing

- [x] 3.1 Implement the `worktree-list` command (list all worktrees in a space, showing branch and commit info) and verify the command runs successfully
- [x] 3.2 Add tests for `worktree-list`: list worktrees in a space, list worktrees in an empty space, detached worktree

## 4. Worktree removal

- [x] 4.1 Implement the `worktree-remove` command (remove a worktree from a space) and verify the command runs successfully
- [x] 4.2 Add tests for `worktree-remove`: successful removal, remove a non-existent worktree

## 5. Worktree cleaning

- [ ] 5.1 Implement the `worktree-clean` command (tidy up a worktree, resetting it to its freshly created state) and verify the command runs successfully
- [ ] 5.2 Implement the `--prune-branches` option (prune branches after verifying every commit is in the base) and verify the option works
- [ ] 5.3 Add tests for `worktree-clean`: successful cleaning, abort due to uncommitted changes, prune branches

## 6. Integration

- [ ] 6.1 Test the integration of all worktree commands and verify they work together (e.g., add a worktree, list it, clean it, remove it)

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.

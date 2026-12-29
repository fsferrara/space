"""Integration tests for the ``space worktree-*`` commands (change task 6.1).

Tests the integration of all worktree commands and verifies they work together:
add, list, clean, remove. The tests create real temporary git repositories under
tmp_path and use a throwaway spaces root, so the real ~/workspace/spaces is
never touched.
"""

import subprocess
import sys

import pytest

from space import cli, space, worktree


@pytest.fixture
def source_repo(tmp_path):
    """A throwaway source repo with one commit on its ``main`` branch.

    The repo is created under ``<tmp_path>/source`` and has its own local
    ``user.email``/``user.name`` so commits succeed without touching the
    global git config.
    """
    repo = tmp_path / "source"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "file.txt").write_text("hello\n", encoding="utf-8")
    _git(repo, "add", "file.txt")
    _git(repo, "commit", "-m", "initial", "--no-gpg-sign")
    return repo


@pytest.fixture
def spaces_root(tmp_path):
    """A throwaway spaces root under tmp_path that already exists."""
    root = tmp_path / "roots"
    root.mkdir()
    return root


def _git(repo, *args):
    """Run a git command inside the given repository; raises on failure."""
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def _create_space_cli(spaces_root, space_name, monkeypatch, capsys):
    """Create a space via the CLI and clear the output buffer."""
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "create", space_name],
    )
    cli.main()
    capsys.readouterr()  # Clear the output buffer.


def _add_worktree_cli(spaces_root, space_name, source_repo, worktree_name=None, monkeypatch={}, capsys=None):
    """Add a worktree via the CLI and return the output."""
    argv = ["space", "--spaces-root", str(spaces_root), "worktree-add", space_name, "--source-repo", str(source_repo)]
    if worktree_name:
        argv.extend(["--name", worktree_name])
    monkeypatch.setattr(sys, "argv", argv)
    cli.main()
    return capsys.readouterr()


def test_full_lifecycle_via_cli(spaces_root, source_repo, monkeypatch, capsys):
    """A complete lifecycle through the CLI: create, add, list, clean, remove.

    Exercises all four worktree commands together through the public CLI
    interface, verifying that each step's output is consistent with the next.
    """
    # Step 1: Create the space via the CLI.
    _create_space_cli(spaces_root, "my-space", monkeypatch, capsys)
    assert (spaces_root / "my-space" / "space.yaml").is_file()

    # Step 2: Add a worktree from the source repo via the CLI.
    result = _add_worktree_cli(spaces_root, "my-space", source_repo, monkeypatch=monkeypatch, capsys=capsys)
    assert result.out == f"{spaces_root}/my-space/source\n"
    wt_path = spaces_root / "my-space" / "source"
    assert wt_path.is_dir()

    # Step 3: List the worktree via the CLI.
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    # The freshly added worktree is detached at the default branch tip.
    expected_commit = _git(source_repo, "rev-parse", "HEAD").strip()[:7]
    assert captured.out == f"source -> (detached) @ {expected_commit}\n"

    # Step 4: Clean the worktree via the CLI.
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-clean",
            "my-space",
            "--worktree",
            str(wt_path),
        ],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""

    # After cleaning, the worktree should still be detached at the default branch tip.
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == f"source -> (detached) @ {expected_commit}\n"

    # Step 5: Remove the worktree via the CLI.
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-remove",
            "my-space",
            "--worktree",
            str(wt_path),
        ],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    assert not wt_path.exists()

    # Step 6: Verify the space no longer contains the worktree.
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == ""


def test_full_lifecycle_custom_name(spaces_root, source_repo, monkeypatch, capsys):
    """A complete lifecycle with a custom worktree name.

    Exercises the --name option on worktree-add and verifies the lifecycle
    works correctly with a non-default worktree directory name.
    """
    # Step 1: Create the space.
    _create_space_cli(spaces_root, "my-space", monkeypatch, capsys)

    # Step 2: Add a worktree with a custom name.
    result = _add_worktree_cli(spaces_root, "my-space", source_repo, "custom-wt", monkeypatch, capsys)
    assert result.out == f"{spaces_root}/my-space/custom-wt\n"
    wt_path = spaces_root / "my-space" / "custom-wt"
    assert wt_path.is_dir()

    # Step 3: List the worktree via the CLI.
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    expected_commit = _git(source_repo, "rev-parse", "HEAD").strip()[:7]
    assert captured.out == f"custom-wt -> (detached) @ {expected_commit}\n"

    # Step 4: Clean the worktree.
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-clean",
            "my-space",
            "--worktree",
            str(wt_path),
        ],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0

    # Step 5: Remove the worktree.
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-remove",
            "my-space",
            "--worktree",
            str(wt_path),
        ],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert not wt_path.exists()


def test_lifecycle_clean_with_prune_branches(spaces_root, source_repo, monkeypatch, capsys):
    """A complete lifecycle with --prune-branches.

    Tests that the --prune-branches option works correctly when exercised
    through the CLI, and that unique-commit branches survive the prune.
    """
    # Step 1: Create the space.
    _create_space_cli(spaces_root, "my-space", monkeypatch, capsys)

    # Step 2: Add a worktree.
    _add_worktree_cli(spaces_root, "my-space", source_repo, monkeypatch=monkeypatch, capsys=capsys)
    wt_path = spaces_root / "my-space" / "source"

    # Step 3: Create a branch fully in the base (pointing at the current commit).
    _git(source_repo, "branch", "in-base-branch", "main")

    # Step 4: Create a branch with a unique commit.
    # First, create a worktree on a branch, then make a unique commit.
    wt2_path = spaces_root / "my-space" / "wt2"
    _git(source_repo, "worktree", "add", "-b", "feature-branch", str(wt2_path))
    (wt2_path / "unique.txt").write_text("unique\n", encoding="utf-8")
    _git(wt2_path, "add", "unique.txt")
    _git(wt2_path, "commit", "-m", "unique commit", "--no-gpg-sign")

    # Step 5: Clean the first worktree with --prune-branches.
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-clean",
            "my-space",
            "--worktree",
            str(wt_path),
            "--prune-branches",
        ],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""

    # Verify the in-base branch was deleted.
    branches = _git(source_repo, "branch", "--format=%(refname:short)").strip().splitlines()
    assert "in-base-branch" not in branches

    # Verify the feature-branch survives (it has a unique commit not in the base).
    assert "feature-branch" in branches

    # Step 6: Clean up the second worktree.
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-remove",
            "my-space",
            "--worktree",
            str(wt2_path),
        ],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert not wt2_path.exists()


def test_cross_command_consistency_two_worktrees(spaces_root, source_repo, monkeypatch, capsys):
    """Cross-command consistency: adding two worktrees and listing them.

    Verifies that after adding two worktrees from the same source repo,
    worktree-list shows both in sorted order, and after removing one,
    worktree-list shows only the other.
    """
    # Step 1: Create the space.
    _create_space_cli(spaces_root, "my-space", monkeypatch, capsys)

    # Step 2: Add the first worktree.
    _add_worktree_cli(spaces_root, "my-space", source_repo, monkeypatch=monkeypatch, capsys=capsys)
    wt1_path = spaces_root / "my-space" / "source"

    # Step 3: Add the second worktree with a custom name.
    _add_worktree_cli(spaces_root, "my-space", source_repo, "second-wt", monkeypatch=monkeypatch, capsys=capsys)
    wt2_path = spaces_root / "my-space" / "second-wt"

    # Step 4: List both worktrees.
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    expected_commit = _git(source_repo, "rev-parse", "HEAD").strip()[:7]
    # Both worktrees should be listed in sorted order.
    assert captured.out == f"second-wt -> (detached) @ {expected_commit}\nsource -> (detached) @ {expected_commit}\n"

    # Step 5: Remove the first worktree.
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-remove",
            "my-space",
            "--worktree",
            str(wt1_path),
        ],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert not wt1_path.exists()

    # Step 6: List worktrees again; only the second should remain.
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == f"second-wt -> (detached) @ {expected_commit}\n"


def test_lifecycle_after_checkout_branch_inside_worktree(spaces_root, source_repo, monkeypatch, capsys):
    """A lifecycle that checks out a branch inside the worktree and lists it.

    Verifies that after checking out a branch inside the worktree, the
    worktree-list command shows the branch label correctly.
    """
    # Step 1: Create the space.
    _create_space_cli(spaces_root, "my-space", monkeypatch, capsys)

    # Step 2: Add a worktree.
    _add_worktree_cli(spaces_root, "my-space", source_repo, monkeypatch=monkeypatch, capsys=capsys)
    wt_path = spaces_root / "my-space" / "source"

    # Step 3: Check out a branch inside the worktree.
    _git(wt_path, "checkout", "-b", "my-feature")

    # Step 4: List the worktree; it should show the branch, not (detached).
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    expected_commit = _git(wt_path, "rev-parse", "HEAD").strip()[:7]
    assert captured.out == f"source -> my-feature @ {expected_commit}\n"

    # Step 5: Clean the worktree; it should reset to detached.
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-clean",
            "my-space",
            "--worktree",
            str(wt_path),
        ],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0

    # Step 6: List again; it should now show (detached).
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == f"source -> (detached) @ {expected_commit}\n"

    # Step 7: Remove the worktree.
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-remove",
            "my-space",
            "--worktree",
            str(wt_path),
        ],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert not wt_path.exists()


def test_cli_worktree_list_empty_space(spaces_root, monkeypatch, capsys):
    """worktree-list on a space with no worktrees succeeds with empty output."""
    # Create the space.
    _create_space_cli(spaces_root, "my-space", monkeypatch, capsys)

    # List worktrees; should succeed with empty output.
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == ""
    assert captured.err == ""


def test_cli_worktree_list_nonexistent_space_fails(spaces_root, monkeypatch, capsys):
    """worktree-list on a nonexistent space fails with a one-line error."""
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "no-such-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    err = captured.err.strip()
    assert err
    assert "\n" not in err
    assert "error:" in err


def test_cli_worktree_remove_nonexistent_fails(spaces_root, monkeypatch, capsys):
    """worktree-remove on a non-existent worktree fails with a one-line error."""
    # Create the space.
    _create_space_cli(spaces_root, "my-space", monkeypatch, capsys)

    # Try to remove a non-existent worktree.
    missing = spaces_root / "my-space" / "no-such-worktree"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-remove",
            "my-space",
            "--worktree",
            str(missing),
        ],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    err = captured.err.strip()
    assert err
    assert "\n" not in err
    assert "error:" in err
    # The space directory is unchanged.
    assert (spaces_root / "my-space").is_dir()


def test_cli_worktree_clean_nonexistent_fails(spaces_root, monkeypatch, capsys):
    """worktree-clean on a non-existent worktree fails with a one-line error."""
    # Create the space.
    _create_space_cli(spaces_root, "my-space", monkeypatch, capsys)

    # Try to clean a non-existent worktree.
    missing = spaces_root / "my-space" / "no-such-worktree"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-clean",
            "my-space",
            "--worktree",
            str(missing),
        ],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    err = captured.err.strip()
    assert err
    assert "\n" not in err
    assert "error:" in err


def test_cli_module_api_interop(spaces_root, source_repo, monkeypatch, capsys):
    """A worktree added via the CLI is visible to the module API and vice versa.

    Verifies that the CLI and the module API operate on the same state:
    a worktree added via the CLI can be listed via the module API, and
    a worktree added via the module API can be listed via the CLI.
    """
    # Step 1: Create the space via the CLI.
    _create_space_cli(spaces_root, "my-space", monkeypatch, capsys)

    # Step 2: Add a worktree via the CLI.
    _add_worktree_cli(spaces_root, "my-space", source_repo, monkeypatch=monkeypatch, capsys=capsys)
    wt_path = spaces_root / "my-space" / "source"

    # Step 3: List via the module API.
    entries = worktree.list_worktrees(spaces_root, "my-space")
    assert len(entries) == 1
    assert entries[0] == ("source", "(detached)", _git(source_repo, "rev-parse", "HEAD").strip()[:7])

    # Step 4: Remove via the module API.
    worktree.remove_worktree(spaces_root, "my-space", wt_path)
    assert not wt_path.exists()

    # Step 5: List via the CLI; should be empty.
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == ""

    # Step 6: Add a worktree via the module API.
    worktree.add_worktree(spaces_root, "my-space", source_repo, worktree_name="module-wt")
    assert (spaces_root / "my-space" / "module-wt").is_dir()

    # Step 7: List via the CLI.
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )
    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == f"module-wt -> (detached) @ {_git(source_repo, "rev-parse", "HEAD").strip()[:7]}\n"

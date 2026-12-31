"""Tests for the ``space worktree-clean`` command (change task 5.3).

Covers the spec scenarios for ``worktree-clean``: successful cleaning, abort due
to uncommitted changes, and prune branches, plus the CLI dispatch. The tests
create real temporary git repositories under tmp_path and use a throwaway spaces
root, so the real ~/workspace/spaces is never touched.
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


def test_clean_worktree_resets_to_detached_at_default_branch_tip(spaces_root, source_repo):
    """A successful cleaning resets a worktree to a detached HEAD at the default branch tip."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    # A worktree on a real branch, created via git worktree add.
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))
    # The worktree is on branch 'feature', clean.
    assert worktree._current_branch(wt) == "feature"

    worktree.clean_worktree(spaces_root, "my-space", wt)

    # The worktree is now detached at the tip of the default branch.
    assert worktree._current_branch(wt) == "(detached)"
    head = _git(wt, "rev-parse", "HEAD").strip()
    assert head == _git(source_repo, "rev-parse", "main").strip()


def test_clean_worktree_aborts_on_uncommitted_changes(spaces_root, source_repo):
    """A worktree with uncommitted changes aborts the cleanup and leaves it untouched."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))
    # Modify a file in the worktree (uncommitted change).
    (wt / "file.txt").write_text("modified\n", encoding="utf-8")

    with pytest.raises(ValueError, match="uncommitted changes"):
        worktree.clean_worktree(spaces_root, "my-space", wt)

    # The worktree is untouched: the file is still modified, and it's still on 'feature'.
    assert (wt / "file.txt").read_text(encoding="utf-8") == "modified\n"
    assert worktree._current_branch(wt) == "feature"


def test_clean_worktree_prunes_branches_in_base(spaces_root, source_repo):
    """A branch fully merged into the base is deleted when pruning branches."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    # Create a worktree on a branch, then create another branch pointing at an older commit.
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))
    # Create a branch 'merged' pointing at the current commit (the tip of main).
    _git(source_repo, "branch", "merged", "main")

    worktree.clean_worktree(spaces_root, "my-space", wt, prune_branches=True)

    # The 'merged' branch is deleted (since it's fully in the base).
    branches = _git(source_repo, "branch", "--format=%(refname:short)").strip().splitlines()
    assert "merged" not in branches
    # The 'feature' branch is also deleted (it's fully in the base, and no longer checked out).
    assert "feature" not in branches


def test_clean_worktree_preserves_branches_with_unique_commits(spaces_root, tmp_path):
    """A branch with a commit NOT in the base is not deleted when pruning branches."""
    # Create a source repo with two commits on main.
    repo = tmp_path / "source"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "file.txt").write_text("hello\n", encoding="utf-8")
    _git(repo, "add", "file.txt")
    _git(repo, "commit", "-m", "initial", "--no-gpg-sign")
    # Add a second commit to main.
    (repo / "file.txt").write_text("hello world\n", encoding="utf-8")
    _git(repo, "commit", "-am", "second", "--no-gpg-sign")

    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    # Create a worktree on a branch, then create another branch with a unique commit.
    _git(repo, "worktree", "add", "-b", "feature", str(wt))
    # Inside the worktree, make a unique commit on the 'feature' branch.
    (wt / "unique.txt").write_text("unique\n", encoding="utf-8")
    _git(wt, "add", "unique.txt")
    _git(wt, "commit", "-m", "unique commit", "--no-gpg-sign")

    worktree.clean_worktree(spaces_root, "my-space", wt, prune_branches=True)

    # The 'feature' branch survives (it has a unique commit not in the base).
    branches = _git(repo, "branch", "--format=%(refname:short)").strip().splitlines()
    assert "feature" in branches


def test_cli_worktree_clean_success(spaces_root, source_repo, monkeypatch, capsys):
    """The CLI exits 0 on a successful cleaning."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))

    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-clean", "my-space", "--worktree", str(wt)],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    # The worktree is now detached.
    assert worktree._current_branch(wt) == "(detached)"


def test_cli_worktree_clean_uncommitted_changes_fails(spaces_root, source_repo, monkeypatch, capsys):
    """The CLI fails with a one-line error when there are uncommitted changes."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))
    # Modify a file in the worktree (uncommitted change).
    (wt / "file.txt").write_text("modified\n", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-clean", "my-space", "--worktree", str(wt)],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    err = captured.err.strip()
    assert err
    assert "\n" not in err
    assert "error:" in err
    # The worktree is untouched.
    assert (wt / "file.txt").read_text(encoding="utf-8") == "modified\n"


def test_cli_worktree_clean_prune_branches(spaces_root, source_repo, monkeypatch, capsys):
    """The CLI honors ``--prune-branches`` and deletes branches fully merged into the base."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))
    # Create a branch 'merged' pointing at the current commit (the tip of main).
    _git(source_repo, "branch", "merged", "main")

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
            str(wt),
            "--prune-branches",
        ],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    # The 'merged' branch is deleted.
    branches = _git(source_repo, "branch", "--format=%(refname:short)").strip().splitlines()
    assert "merged" not in branches


def test_clean_worktree_accepts_name(spaces_root, source_repo):
    """A bare worktree name is resolved against the space directory."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))

    # Pass the name only (not the full path); it resolves to <spaces-root>/my-space/feature-wt.
    worktree.clean_worktree(spaces_root, "my-space", "feature-wt")

    assert worktree._current_branch(wt) == "(detached)"


def test_clean_worktree_nonexistent_name_fails(spaces_root, source_repo):
    """A name that does not resolve to an existing worktree directory produces an error."""
    space.create_space(spaces_root, "my-space")

    with pytest.raises(ValueError, match="does not exist"):
        worktree.clean_worktree(spaces_root, "my-space", "no-such-worktree")

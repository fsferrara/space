"""Tests for the ``space worktree-remove`` command (change task 4.2).

Covers the spec scenarios for ``worktree-remove``: successful removal and
removing a non-existent worktree, plus the CLI dispatch. The tests create real
temporary git repositories under tmp_path and use a throwaway spaces root, so
the real ~/workspace/spaces is never touched.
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


def _worktree_list(source_repo):
    """The raw output of ``git worktree list`` in the source repo."""
    return _git(source_repo, "worktree", "list")


def test_remove_worktree_deletes_directory(spaces_root, source_repo):
    """A successful removal deletes the worktree directory."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))
    assert wt.is_dir()

    worktree.remove_worktree(spaces_root, "my-space", wt)

    assert not wt.exists()


def test_remove_worktree_cleans_git_metadata(spaces_root, source_repo):
    """A successful removal cleans up git's internal worktree tracking."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))

    worktree.remove_worktree(spaces_root, "my-space", wt)

    # The worktree no longer appears in the source repo's worktree list.
    assert str(wt) not in _worktree_list(source_repo)
    # The worktree's git metadata under the source repo is gone.
    assert not (source_repo / ".git" / "worktrees" / "feature-wt").exists()


def test_remove_worktree_space_directory_no_longer_contains_worktree(spaces_root, source_repo):
    """After removal, the space directory no longer contains the worktree."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))

    worktree.remove_worktree(spaces_root, "my-space", wt)

    # The space directory still exists but no longer contains the worktree.
    assert (spaces_root / "my-space").is_dir()
    assert not (spaces_root / "my-space" / "feature-wt").exists()
    # The space's own contents (space.yaml) are untouched.
    assert (spaces_root / "my-space" / "space.yaml").is_file()


def test_remove_worktree_nonexistent_path_raises(spaces_root, source_repo):
    """A non-existent worktree path produces a one-line ValueError."""
    space.create_space(spaces_root, "my-space")
    missing = spaces_root / "my-space" / "no-such-worktree"

    with pytest.raises(ValueError, match="does not exist"):
        worktree.remove_worktree(spaces_root, "my-space", missing)

    # Nothing was modified: the space directory is unchanged.
    assert (spaces_root / "my-space").is_dir()
    assert list((spaces_root / "my-space").iterdir()) == [(spaces_root / "my-space" / "space.yaml")]


def test_remove_worktree_missing_space_raises(spaces_root):
    """A missing space directory produces a one-line ValueError."""
    with pytest.raises(ValueError, match="does not exist"):
        worktree.remove_worktree(spaces_root, "no-such-space", spaces_root / "no-such-space")


def test_remove_worktree_path_outside_space_raises(spaces_root, source_repo, tmp_path):
    """A worktree path outside the space is rejected, not deleted."""
    space.create_space(spaces_root, "my-space")
    outside = tmp_path / "outside-wt"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep me\n", encoding="utf-8")

    with pytest.raises(ValueError):
        worktree.remove_worktree(spaces_root, "my-space", outside)

    # The outside directory is untouched.
    assert (outside / "keep.txt").is_file()


def test_remove_worktree_non_git_directory_raises(spaces_root, tmp_path):
    """A plain directory that is not a git worktree produces an OSError."""
    space.create_space(spaces_root, "my-space")
    plain = spaces_root / "my-space" / "plain-dir"
    plain.mkdir()

    # git worktree remove refuses: the path is not a working tree.
    with pytest.raises(OSError):
        worktree.remove_worktree(spaces_root, "my-space", plain)

    # The directory is untouched (git refuses, so nothing is deleted).
    assert plain.is_dir()


def test_cli_worktree_remove_success(spaces_root, source_repo, monkeypatch, capsys):
    """The CLI exits 0 on a successful removal."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))

    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-remove", "my-space", "--worktree", str(wt)],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    assert not wt.exists()
    assert str(wt) not in _worktree_list(source_repo)


def test_cli_worktree_remove_nonexistent_fails(spaces_root, monkeypatch, capsys):
    """The CLI fails with a one-line error for a non-existent worktree."""
    space.create_space(spaces_root, "my-space")
    missing = spaces_root / "my-space" / "no-such-worktree"

    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-remove", "my-space", "--worktree", str(missing)],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    err = captured.err.strip()
    assert err
    assert "\n" not in err
    assert "error:" in err
    # Nothing was modified.
    assert (spaces_root / "my-space").is_dir()


def test_remove_worktree_accepts_name(spaces_root, source_repo):
    """A bare worktree name is resolved against the space directory."""
    space.create_space(spaces_root, "my-space")
    _git(source_repo, "worktree", "add", str(spaces_root / "my-space" / "feature-wt"))

    # Pass the name only (not the full path); it resolves to <spaces-root>/my-space/feature-wt.
    worktree.remove_worktree(spaces_root, "my-space", "feature-wt")

    assert not (spaces_root / "my-space" / "feature-wt").exists()


def test_remove_worktree_nonexistent_name_fails(spaces_root, source_repo):
    """A name that does not resolve to an existing worktree directory produces an error."""
    space.create_space(spaces_root, "my-space")

    with pytest.raises(ValueError, match="does not exist"):
        worktree.remove_worktree(spaces_root, "my-space", "no-such-worktree")

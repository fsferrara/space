"""Tests for the ``space worktree-list`` command (change task 3.2).

Covers the spec scenarios for ``worktree-list``: listing worktrees in a space,
listing an empty space, and detached worktrees, plus the CLI dispatch. The
tests create real temporary git repositories under tmp_path and use a
throwaway spaces root, so the real ~/workspace/spaces is never touched.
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


def _short_hash(repo):
    """The short hash of the repo's HEAD commit, as the CLI would report it."""
    return _git(repo, "rev-parse", "--short", "HEAD").strip()


def test_list_worktrees_lists_each_worktree(spaces_root, source_repo):
    """A space with a branch worktree lists it as ``(name, branch, commit)``."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    # A worktree on a real branch, created via git worktree add.
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))

    entries = worktree.list_worktrees(spaces_root, "my-space")

    assert entries == [("feature-wt", "feature", _short_hash(source_repo))]


def test_list_worktrees_empty_space(spaces_root, tmp_path):
    """A space with no worktrees succeeds and lists nothing."""
    space.create_space(spaces_root, "my-space")

    assert worktree.list_worktrees(spaces_root, "my-space") == []

    # Plain directories under the space are not git worktrees, so they are
    # not listed either.
    (spaces_root / "my-space" / "plain-dir").mkdir()
    assert worktree.list_worktrees(spaces_root, "my-space") == []


def test_list_worktrees_ignores_hidden_directories(spaces_root, source_repo):
    """Hidden directories under the space are never listed."""
    space.create_space(spaces_root, "my-space")
    hidden = spaces_root / "my-space" / ".git"
    hidden.mkdir()
    (hidden / "config").write_text("[core]\n", encoding="utf-8")

    assert worktree.list_worktrees(spaces_root, "my-space") == []


def test_list_worktrees_detached_worktree(spaces_root, source_repo):
    """A detached worktree shows ``(detached)`` as the branch."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "detached-wt"
    _git(source_repo, "worktree", "add", "--detach", str(wt))

    entries = worktree.list_worktrees(spaces_root, "my-space")

    assert entries == [("detached-wt", "(detached)", _short_hash(source_repo))]


def test_list_worktrees_nonexistent_space_raises(spaces_root):
    """A missing space directory produces a one-line ValueError."""
    with pytest.raises(ValueError, match="does not exist"):
        worktree.list_worktrees(spaces_root, "no-such-space")


def test_cli_worktree_list_prints_formatted_lines(spaces_root, source_repo, monkeypatch, capsys):
    """The CLI prints one ``<name> -> <branch> @ <commit>`` line per worktree."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "feature-wt"
    _git(source_repo, "worktree", "add", "-b", "feature", str(wt))

    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == f"feature-wt -> feature @ {_short_hash(source_repo)}\n"
    assert captured.err == ""


def test_cli_worktree_list_empty_space(spaces_root, monkeypatch, capsys):
    """The CLI succeeds with empty output when the space has no worktrees."""
    space.create_space(spaces_root, "my-space")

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


def test_cli_worktree_list_detached_worktree(spaces_root, source_repo, monkeypatch, capsys):
    """The CLI shows ``(detached)`` as the branch for a detached worktree."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "detached-wt"
    _git(source_repo, "worktree", "add", "--detach", str(wt))

    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-list", "my-space"],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == f"detached-wt -> (detached) @ {_short_hash(source_repo)}\n"
    assert captured.err == ""


def test_cli_worktree_list_missing_space_fails(spaces_root, monkeypatch, capsys):
    """The CLI fails with a one-line error for a nonexistent space."""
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

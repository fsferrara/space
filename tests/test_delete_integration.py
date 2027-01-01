"""Integration tests for the ``space delete`` command (change tasks 6.1, 6.2, 6.3).

These are end-to-end tests: they exercise the full delete flow through the public
CLI entry point against real throwaway git repositories and throwaway spaces roots
created under tmp_path, so the real ~/workspace/spaces is never touched.

Unlike the CLI-level delete tests in ``test_cli.py`` (which check exit codes and
basic directory removal), these tests additionally verify the *git metadata*
consequences of a teardown: after a successful delete the source repository's
internal worktree bookkeeping (``.git/worktrees/<name>`` and its ``worktree list``
entry) must be gone, and after a gate abort nothing at all must be removed --
including the source repository's worktree metadata.

Test organization mirrors the task sections:

- 6.1: deleting a clean space end-to-end (gate passes, teardown removes the
  worktree and the space, git metadata cleaned up, source repo stays healthy).
- 6.2: the ``--force`` flag (a dirty worktree or unique commits is deleted and the
  git metadata is cleaned up despite the pending changes/commits).
- 6.3: the gate aborts (a dirty worktree or unique commits aborts the deletion and
  removes nothing, leaving the source repository's metadata untouched).
"""

import subprocess
import sys

import pytest

from space import cli, space


# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------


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


def _delete_cli(spaces_root, space_name, monkeypatch, capsys, force=False):
    """Run ``space delete`` via the CLI; return the exit code and captured output."""
    argv = ["space", "--spaces-root", str(spaces_root), "delete", space_name]
    if force:
        argv.append("--force")
    monkeypatch.setattr(sys, "argv", argv)
    exit_code = cli.main()
    return exit_code, capsys.readouterr()


def _worktree_metadata_dir(source_repo, worktree_name):
    """Return the path of the worktree's metadata directory inside the source repo.

    ``git worktree add`` stores per-worktree bookkeeping under the source repo's
    ``.git/worktrees/<name>`` directory; removing a worktree must clean this up.
    """
    return source_repo / ".git" / "worktrees" / worktree_name


def _source_worktree_list(source_repo):
    """Return the set of worktree paths the source repo currently tracks."""
    listing = _git(source_repo, "worktree", "list", "--porcelain")
    paths = set()
    for line in listing.splitlines():
        if line.startswith("worktree "):
            paths.add(line[len("worktree ") :].strip())
    return paths


# ---------------------------------------------------------------------------
# 6.1: deleting a clean space end-to-end
# ---------------------------------------------------------------------------


def test_delete_clean_space_via_cli(spaces_root, source_repo, monkeypatch, capsys):
    """A clean worktree is removed and the space directory is deleted (task 6.1)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 0
    assert captured.err == ""
    assert not wt.exists()
    assert not (spaces_root / "my-space").exists()


def test_delete_clean_space_removes_git_metadata(spaces_root, source_repo, monkeypatch, capsys):
    """A clean deletion also cleans up the source repo's worktree metadata (task 6.1)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")

    # The worktree is tracked by the source repo before deletion.
    assert str(wt) in _source_worktree_list(source_repo)

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 0
    # The worktree's metadata directory inside the source repo is gone.
    assert not _worktree_metadata_dir(source_repo, "source").exists()
    # The source repo no longer lists the deleted worktree.
    assert str(wt) not in _source_worktree_list(source_repo)


def test_delete_clean_space_leaves_source_repo_healthy(spaces_root, source_repo, monkeypatch, capsys):
    """After deleting a clean space, the source repo still works (task 6.1)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 0
    # The source repo is still a healthy git repository: its main branch and
    # initial commit are intact, and git commands still run.
    assert "main" in _git(source_repo, "branch", "--format=%(refname:short)").strip()
    assert _git(source_repo, "rev-parse", "main").strip() == _git(source_repo, "rev-parse", "HEAD").strip()
    assert (source_repo / "file.txt").read_text(encoding="utf-8") == "hello\n"


def test_delete_clean_space_with_no_worktrees(spaces_root, monkeypatch, capsys):
    """A space with no worktrees is removed entirely (task 6.1)."""
    space.create_space(spaces_root, "my-space")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 0
    assert captured.err == ""
    assert not (spaces_root / "my-space").exists()


def test_delete_clean_space_with_custom_named_worktree(spaces_root, source_repo, monkeypatch, capsys):
    """A clean space with a custom-named worktree is removed end-to-end (task 6.1)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "custom-wt"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 0
    assert captured.err == ""
    assert not wt.exists()
    assert not (spaces_root / "my-space").exists()
    # The custom-named worktree's metadata is cleaned up too.
    assert not _worktree_metadata_dir(source_repo, "custom-wt").exists()


# ---------------------------------------------------------------------------
# 6.2: the --force flag
# ---------------------------------------------------------------------------


def test_delete_with_force_removes_dirty_worktree(spaces_root, source_repo, monkeypatch, capsys):
    """With --force, a dirty worktree is removed and the space is deleted (task 6.2)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "file.txt").write_text("modified\n", encoding="utf-8")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys, force=True)

    assert exit_code == 0
    assert captured.err == ""
    assert not wt.exists()
    assert not (spaces_root / "my-space").exists()


def test_delete_with_force_cleans_dirty_worktree_metadata(spaces_root, source_repo, monkeypatch, capsys):
    """A forced deletion of a dirty worktree also cleans up its git metadata (task 6.2)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "file.txt").write_text("modified\n", encoding="utf-8")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys, force=True)

    assert exit_code == 0
    assert not _worktree_metadata_dir(source_repo, "source").exists()
    assert str(wt) not in _source_worktree_list(source_repo)


def test_delete_with_force_removes_unique_commit_worktree(spaces_root, source_repo, monkeypatch, capsys):
    """With --force, a worktree carrying unique commits is removed (task 6.2)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "new.txt").write_text("unique\n", encoding="utf-8")
    _git(wt, "add", "new.txt")
    _git(wt, "commit", "-m", "unique commit", "--no-gpg-sign")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys, force=True)

    assert exit_code == 0
    assert captured.err == ""
    assert not wt.exists()
    assert not (spaces_root / "my-space").exists()


def test_delete_with_force_unique_commit_worktree_metadata(spaces_root, source_repo, monkeypatch, capsys):
    """A forced deletion of a unique-commit worktree cleans up its git metadata (task 6.2)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "new.txt").write_text("unique\n", encoding="utf-8")
    _git(wt, "add", "new.txt")
    _git(wt, "commit", "-m", "unique commit", "--no-gpg-sign")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys, force=True)

    assert exit_code == 0
    # The unique commit is gone along with the worktree and its metadata.
    assert not _worktree_metadata_dir(source_repo, "source").exists()
    assert str(wt) not in _source_worktree_list(source_repo)


def test_delete_with_force_removes_multiple_dirty_worktrees(spaces_root, source_repo, monkeypatch, capsys):
    """With --force, every worktree in the space is removed (task 6.2)."""
    space.create_space(spaces_root, "my-space")
    wt1 = spaces_root / "my-space" / "wt1"
    wt2 = spaces_root / "my-space" / "wt2"
    _git(source_repo, "worktree", "add", "--detach", str(wt1), "main")
    _git(source_repo, "worktree", "add", "--detach", str(wt2), "main")
    (wt1 / "file.txt").write_text("modified\n", encoding="utf-8")
    (wt2 / "other.txt").write_text("untracked\n", encoding="utf-8")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys, force=True)

    assert exit_code == 0
    assert not wt1.exists()
    assert not wt2.exists()
    assert not (spaces_root / "my-space").exists()


# ---------------------------------------------------------------------------
# 6.3: the gate aborts
# ---------------------------------------------------------------------------


def test_delete_dirty_worktree_without_force_aborts(spaces_root, source_repo, monkeypatch, capsys):
    """A dirty worktree aborts the deletion and removes nothing (task 6.3)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "file.txt").write_text("modified\n", encoding="utf-8")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 1
    assert "uncommitted changes" in captured.err
    # The space directory is unchanged.
    assert (spaces_root / "my-space").is_dir()
    assert wt.is_dir()


def test_delete_dirty_worktree_without_force_leaves_metadata(spaces_root, source_repo, monkeypatch, capsys):
    """A gate abort leaves the source repo's worktree metadata untouched (task 6.3)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "file.txt").write_text("modified\n", encoding="utf-8")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 1
    # The worktree is still tracked by the source repo: the abort removed nothing.
    assert str(wt) in _source_worktree_list(source_repo)
    assert _worktree_metadata_dir(source_repo, "source").is_dir()


def test_delete_unique_commits_without_force_aborts(spaces_root, source_repo, monkeypatch, capsys):
    """A worktree with unique commits aborts the deletion and removes nothing (task 6.3)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "new.txt").write_text("unique\n", encoding="utf-8")
    _git(wt, "add", "new.txt")
    _git(wt, "commit", "-m", "unique commit", "--no-gpg-sign")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 1
    assert "unique commits" in captured.err
    # The space directory is unchanged.
    assert (spaces_root / "my-space").is_dir()
    assert wt.is_dir()


def test_delete_unique_commits_without_force_leaves_metadata(spaces_root, source_repo, monkeypatch, capsys):
    """A gate abort on unique commits removes nothing, metadata included (task 6.3)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "new.txt").write_text("unique\n", encoding="utf-8")
    _git(wt, "add", "new.txt")
    _git(wt, "commit", "-m", "unique commit", "--no-gpg-sign")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 1
    # The unique commit is still there and the worktree is still tracked.
    assert str(wt) in _source_worktree_list(source_repo)
    assert _worktree_metadata_dir(source_repo, "source").is_dir()


def test_delete_gate_error_message_is_one_line(spaces_root, source_repo, monkeypatch, capsys):
    """The gate abort produces a single-line error naming the problem (task 6.3)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "file.txt").write_text("modified\n", encoding="utf-8")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 1
    err = captured.err.strip()
    assert err
    assert "\n" not in err
    assert "error:" in err
    assert "uncommitted changes" in err
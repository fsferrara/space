"""Tests for the space CLI: parser registration, the `version` command, and
the `delete` command (change tasks 1.3, 4.3).

The version command only reads package metadata, so no filesystem access happens
there. The delete tests create real temporary git repositories under tmp_path and
use a throwaway spaces root, so the real ~/workspace/spaces is never touched.
"""

import importlib.metadata
import shutil
import subprocess
import sys

import pytest

from space import cli, space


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


def test_build_parser_registers_create_subcommand():
    parser = cli.build_parser()
    args = parser.parse_args(["create", "my-space"])
    assert args.command == "create"
    assert args.name == "my-space"


def test_build_parser_registers_list_subcommand():
    parser = cli.build_parser()
    args = parser.parse_args(["list"])
    assert args.command == "list"


def test_build_parser_registers_delete_subcommand():
    parser = cli.build_parser()
    args = parser.parse_args(["delete", "my-space"])
    assert args.command == "delete"
    assert args.space == "my-space"
    assert args.force is False


def test_build_parser_registers_delete_force_flag():
    parser = cli.build_parser()
    args = parser.parse_args(["delete", "my-space", "--force"])
    assert args.command == "delete"
    assert args.space == "my-space"
    assert args.force is True


def test_build_parser_registers_version_subcommand():
    parser = cli.build_parser()
    args = parser.parse_args(["version"])
    assert args.command == "version"


def test_cli_version_prints_package_metadata_version(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["space", "version"])

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == importlib.metadata.version("space") + "\n"
    assert captured.err == ""


# ---------------------------------------------------------------------------
# Delete command (change task 4.3)
#
# The tests below create real temporary git repositories under tmp_path and use
# a throwaway spaces root, so the real ~/workspace/spaces is never touched.
# ---------------------------------------------------------------------------


def _delete_cli(spaces_root, space_name, monkeypatch, capsys, force=False):
    """Run ``space delete`` via the CLI; return the exit code and output."""
    argv = ["space", "--spaces-root", str(spaces_root), "delete", space_name]
    if force:
        argv.append("--force")
    monkeypatch.setattr(sys, "argv", argv)
    exit_code = cli.main()
    return exit_code, capsys.readouterr()


def test_delete_clean_space_with_worktree(spaces_root, source_repo, monkeypatch, capsys):
    """A clean worktree is removed and the space directory is deleted."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 0
    assert captured.err == ""
    assert not wt.exists()
    assert not (spaces_root / "my-space").exists()


def test_delete_space_with_no_worktrees(spaces_root, monkeypatch, capsys):
    """A space with no worktrees is removed entirely."""
    space.create_space(spaces_root, "my-space")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys)

    assert exit_code == 0
    assert captured.err == ""
    assert not (spaces_root / "my-space").exists()


def test_delete_dirty_worktree_aborts_without_force(spaces_root, source_repo, monkeypatch, capsys):
    """A dirty worktree aborts the deletion and removes nothing."""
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


def test_delete_unique_commits_aborts_without_force(spaces_root, source_repo, monkeypatch, capsys):
    """A worktree with unique commits aborts the deletion and removes nothing."""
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


def test_delete_with_force_skips_gate(spaces_root, source_repo, monkeypatch, capsys):
    """With --force, a dirty worktree is removed and the space is deleted."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "file.txt").write_text("modified\n", encoding="utf-8")

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys, force=True)

    assert exit_code == 0
    assert captured.err == ""
    assert not wt.exists()
    assert not (spaces_root / "my-space").exists()


def test_delete_unmanaged_directory_errors(spaces_root, monkeypatch, capsys):
    """A directory without space.yaml is not a managed space and is not removed."""
    unmanaged = spaces_root / "my-dir"
    unmanaged.mkdir()

    exit_code, captured = _delete_cli(spaces_root, "my-dir", monkeypatch, capsys)

    assert exit_code == 1
    assert "not a managed space" in captured.err
    # The unmanaged directory is unchanged.
    assert unmanaged.is_dir()


def test_delete_nonexistent_space_errors(spaces_root, monkeypatch, capsys):
    """A nonexistent space fails with a one-line error."""
    exit_code, captured = _delete_cli(spaces_root, "no-such-space", monkeypatch, capsys)

    assert exit_code == 1
    assert "does not exist" in captured.err
    assert captured.out == ""


def test_delete_source_repo_gone_falls_back(spaces_root, source_repo, monkeypatch, capsys):
    """When the source repo is gone, the worktree directory is removed via fallback.

    The worktree's ``.git`` gitfile points at the (now deleted) source repo, so
    ``git worktree remove`` cannot run; the teardown falls back to recursive
    deletion of the worktree directory, then removes the space directory. The
    gate conservatively flags the unverifiable worktree, so --force is needed to
    reach the teardown.
    """
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")

    # Delete the source repo, so the gitfile points at a nonexistent path.
    shutil.rmtree(source_repo)

    exit_code, captured = _delete_cli(spaces_root, "my-space", monkeypatch, capsys, force=True)

    assert exit_code == 0
    assert captured.err == ""
    assert not wt.exists()
    assert not (spaces_root / "my-space").exists()
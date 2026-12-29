"""Tests for the ``space worktree-add`` command (change task 2.3).

Covers the spec scenarios for ``worktree-add``: successful addition, custom
name, invalid source repository, and name collision. The tests create real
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


def test_detect_default_branch_uses_remote_head(tmp_path):
    """Default branch detection reads the remote's default branch (origin/HEAD)."""
    # Build a remote whose HEAD points at a non-default-looking branch name, with
    # at least one commit so the clone establishes origin/HEAD for that branch.
    remote = tmp_path / "remote"
    remote.mkdir()
    _git(remote, "init", "-b", "trunk")
    _git(remote, "config", "user.email", "test@example.com")
    _git(remote, "config", "user.name", "Test User")
    (remote / "file.txt").write_text("hello\n", encoding="utf-8")
    _git(remote, "add", "file.txt")
    _git(remote, "commit", "-m", "initial", "--no-gpg-sign")

    clone = tmp_path / "clone"
    _git(tmp_path, "clone", str(remote), str(clone))
    _git(clone, "config", "user.email", "test@example.com")
    _git(clone, "config", "user.name", "Test User")

    assert worktree._detect_default_branch(clone) == "trunk"


def test_detect_default_branch_falls_back_to_main(tmp_path):
    """Without a remote default branch, detection falls back to local ``main``."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "file.txt").write_text("hello\n", encoding="utf-8")
    _git(repo, "add", "file.txt")
    _git(repo, "commit", "-m", "initial", "--no-gpg-sign")

    assert worktree._detect_default_branch(repo) == "main"


def test_detect_default_branch_falls_back_to_master(tmp_path):
    """Without a remote default branch, detection falls back to local ``master``."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "master")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "file.txt").write_text("hello\n", encoding="utf-8")
    _git(repo, "add", "file.txt")
    _git(repo, "commit", "-m", "initial", "--no-gpg-sign")

    assert worktree._detect_default_branch(repo) == "master"


def test_detect_default_branch_raises_when_undetectable(tmp_path):
    """A repo with no main/master branch and no remote default branch fails."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "develop")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "file.txt").write_text("hello\n", encoding="utf-8")
    _git(repo, "add", "file.txt")
    _git(repo, "commit", "-m", "initial", "--no-gpg-sign")

    with pytest.raises(ValueError):
        worktree._detect_default_branch(repo)


def test_add_worktree_creates_detached_worktree_at_default_branch_tip(spaces_root, source_repo):
    """A successful addition creates a detached worktree at the default branch tip."""
    space.create_space(spaces_root, "my-space")
    target = worktree.add_worktree(spaces_root, "my-space", source_repo)

    assert target == spaces_root / "my-space" / "source"
    assert target.is_dir()
    # The worktree is a real git worktree: HEAD is detached at the source's tip.
    head = _git(target, "rev-parse", "HEAD").strip()
    assert head == _git(source_repo, "rev-parse", "main").strip()
    # HEAD is detached (symbolic-ref fails when HEAD is not a symbolic ref).
    result = subprocess.run(
        ["git", "-C", str(target), "symbolic-ref", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0


def test_add_worktree_uses_source_basename_by_default(spaces_root, source_repo):
    """The default worktree name is the source repo's directory basename."""
    space.create_space(spaces_root, "my-space")
    target = worktree.add_worktree(spaces_root, "my-space", source_repo)

    assert target.name == "source"


def test_add_worktree_strips_git_suffix_from_default_name(spaces_root, tmp_path):
    """A source repo directory named ``foo.git`` yields worktree name ``foo``."""
    repo = tmp_path / "foo.git"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "file.txt").write_text("hello\n", encoding="utf-8")
    _git(repo, "add", "file.txt")
    _git(repo, "commit", "-m", "initial", "--no-gpg-sign")

    (spaces_root / "my-space").mkdir()
    target = worktree.add_worktree(spaces_root, "my-space", repo)

    assert target == spaces_root / "my-space" / "foo"


def test_add_worktree_honors_custom_name(spaces_root, source_repo):
    """``--name`` (the worktree_name argument) overrides the directory name."""
    space.create_space(spaces_root, "my-space")
    target = worktree.add_worktree(spaces_root, "my-space", source_repo, worktree_name="custom-wt")

    assert target == spaces_root / "my-space" / "custom-wt"
    assert target.is_dir()


def test_add_worktree_nonexistent_source_repo_fails(spaces_root, tmp_path):
    """An invalid (nonexistent) source repo produces an error and creates nothing."""
    missing = tmp_path / "no-such-repo"

    with pytest.raises(ValueError):
        worktree.add_worktree(spaces_root, "my-space", missing)

    # Nothing was created under the space.
    assert not (spaces_root / "my-space").exists()


def test_add_worktree_non_git_directory_source_repo_fails(spaces_root, tmp_path):
    """A directory that is not a git repo produces an error and creates nothing."""
    not_repo = tmp_path / "not-a-repo"
    not_repo.mkdir()

    with pytest.raises(ValueError):
        worktree.add_worktree(spaces_root, "my-space", not_repo)

    assert not (spaces_root / "my-space").exists()


def test_add_worktree_name_collision_fails_and_leaves_directory_untouched(spaces_root, source_repo):
    """A name collision produces an error and does not modify the existing directory."""
    space_dir = spaces_root / "my-space"
    space_dir.mkdir()
    collision = space_dir / "source"
    collision.mkdir()
    sentinel = collision / "keep.txt"
    sentinel.write_text("keep me\n", encoding="utf-8")

    with pytest.raises(FileExistsError):
        worktree.add_worktree(spaces_root, "my-space", source_repo)

    # The existing directory and its contents are untouched.
    assert sentinel.read_text(encoding="utf-8") == "keep me\n"
    assert sorted(p.name for p in space_dir.iterdir()) == ["source"]


def test_cli_worktree_add_prints_path_and_exits_zero(spaces_root, source_repo, monkeypatch, capsys):
    """The CLI prints the worktree path and exits 0 on success."""
    space.create_space(spaces_root, "my-space")
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-add", "my-space", "--source-repo", str(source_repo)],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == f"{spaces_root}/my-space/source\n"
    assert captured.err == ""
    assert (spaces_root / "my-space" / "source" / "file.txt").is_file()


def test_cli_worktree_add_custom_name(spaces_root, source_repo, monkeypatch, capsys):
    """The CLI honors ``--name`` to override the worktree directory name."""
    space.create_space(spaces_root, "my-space")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "space",
            "--spaces-root",
            str(spaces_root),
            "worktree-add",
            "my-space",
            "--source-repo",
            str(source_repo),
            "--name",
            "custom-wt",
        ],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == f"{spaces_root}/my-space/custom-wt\n"
    assert (spaces_root / "my-space" / "custom-wt" / "file.txt").is_file()


def test_cli_worktree_add_invalid_source_repo_fails(spaces_root, tmp_path, monkeypatch, capsys):
    """The CLI fails with a one-line error when the source repo is invalid."""
    missing = tmp_path / "no-such-repo"
    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-add", "my-space", "--source-repo", str(missing)],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    err = captured.err.strip()
    assert err
    assert "\n" not in err
    assert "error:" in err
    # Nothing was created.
    assert not (spaces_root / "my-space").exists()


def test_cli_worktree_add_name_collision_fails(spaces_root, source_repo, monkeypatch, capsys):
    """The CLI fails with a one-line error on a name collision, leaving the directory untouched."""
    space_dir = spaces_root / "my-space"
    space_dir.mkdir()
    collision = space_dir / "source"
    collision.mkdir()
    sentinel = collision / "keep.txt"
    sentinel.write_text("keep me\n", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        ["space", "--spaces-root", str(spaces_root), "worktree-add", "my-space", "--source-repo", str(source_repo)],
    )

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    err = captured.err.strip()
    assert err
    assert "\n" not in err
    assert "error:" in err
    # The existing directory is untouched.
    assert sentinel.read_text(encoding="utf-8") == "keep me\n"

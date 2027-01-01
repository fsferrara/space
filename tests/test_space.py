"""Unit tests for space name validation and the deletion gate (change tasks 3.1, 2.3).

The name-validation tests use plain string arguments only; no filesystem
access happens there. The gate-checking tests create real temporary git
repositories under tmp_path and use a throwaway spaces root, so the real
~/workspace/spaces is never touched.
"""

import shutil
import subprocess

import pytest

from space import space


@pytest.mark.parametrize("name", ["feature-auth", "my_space2", "A1", "a-b_c9"])
def test_valid_names_are_accepted(name):
    assert space.validate_space_name(name) is None


@pytest.mark.parametrize("name", ["my space", " leading", "trailing ", "my\tname"])
def test_names_with_whitespace_are_rejected(name):
    with pytest.raises(ValueError):
        space.validate_space_name(name)


@pytest.mark.parametrize("name", ["foo/bar", "foo\\bar"])
def test_names_with_path_separators_are_rejected(name):
    with pytest.raises(ValueError):
        space.validate_space_name(name)


def test_leading_hyphen_is_rejected():
    with pytest.raises(ValueError):
        space.validate_space_name("-bad")


def test_empty_name_is_rejected():
    with pytest.raises(ValueError):
        space.validate_space_name("")


def test_leading_underscore_is_rejected():
    with pytest.raises(ValueError):
        space.validate_space_name("_bad")


def test_error_message_is_one_line_and_names_the_pattern():
    with pytest.raises(ValueError) as excinfo:
        space.validate_space_name("my space")

    message = str(excinfo.value)
    assert message == f"invalid space name 'my space': must match {space.NAME_PATTERN}"
    assert "\n" not in message


# ---------------------------------------------------------------------------
# Gate checking (change task 2.3)
#
# The tests below create real temporary git repositories under tmp_path and use
# a throwaway spaces root, so the real ~/workspace/spaces is never touched.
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


def test_gate_passes_for_clean_space_with_no_worktrees(spaces_root):
    """A space with no worktrees passes the gate (nothing to lose)."""
    space.create_space(spaces_root, "my-space")

    problems = space.check_space_gate(spaces_root, "my-space")

    assert problems == []


def test_gate_passes_for_clean_worktree(spaces_root, source_repo):
    """A worktree parked at the tip of the default branch, with no changes, passes."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")

    problems = space.check_space_gate(spaces_root, "my-space")

    assert problems == []


def test_gate_flags_unstaged_modification(spaces_root, source_repo):
    """A worktree with an unstaged modification to a tracked file is dirty."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "file.txt").write_text("modified\n", encoding="utf-8")

    problems = space.check_space_gate(spaces_root, "my-space")

    assert any("uncommitted changes" in p for p in problems)


def test_gate_flags_staged_modification(spaces_root, source_repo):
    """A worktree with a staged modification to a tracked file is dirty."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "file.txt").write_text("staged\n", encoding="utf-8")
    _git(wt, "add", "file.txt")

    problems = space.check_space_gate(spaces_root, "my-space")

    assert any("uncommitted changes" in p for p in problems)


def test_gate_flags_untracked_file(spaces_root, source_repo):
    """A worktree with an untracked file is dirty."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "untracked.txt").write_text("untracked\n", encoding="utf-8")

    problems = space.check_space_gate(spaces_root, "my-space")

    assert any("uncommitted changes" in p for p in problems)


def test_gate_flags_unique_commits_on_detached_head(spaces_root, source_repo):
    """A worktree whose HEAD has a commit not reachable from any branch is flagged.

    The worktree is parked at the tip of ``main`` (commit A). A new commit B is
    made on the detached HEAD. Commit B is not reachable from any branch,
    remote-tracking ref, or other worktree, so it would be lost if the
    worktree were deleted.
    """
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "new.txt").write_text("unique\n", encoding="utf-8")
    _git(wt, "add", "new.txt")
    _git(wt, "commit", "-m", "unique commit", "--no-gpg-sign")

    problems = space.check_space_gate(spaces_root, "my-space")

    assert any("unique commits" in p for p in problems)


def test_gate_does_not_flag_commit_reachable_from_branch(spaces_root, source_repo):
    """A commit that exists on a branch is not flagged as unique.

    The worktree is parked at the tip of ``main`` (commit A). A new commit B is
    made on the detached HEAD, but a branch ``feature`` is then created pointing
    at B. Commit B is now reachable from the branch ``feature``, so it is
    protected and not flagged as unique.
    """
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "new.txt").write_text("shared\n", encoding="utf-8")
    _git(wt, "add", "new.txt")
    _git(wt, "commit", "-m", "shared commit", "--no-gpg-sign")
    # Create a branch pointing at the current HEAD (which includes the new commit).
    _git(wt, "branch", "feature")

    problems = space.check_space_gate(spaces_root, "my-space")

    # The commit is on the branch, so it is not unique.
    assert not any("unique commits" in p for p in problems)


def test_gate_does_not_flag_commit_reachable_from_remote(spaces_root, source_repo, tmp_path):
    """A commit that exists on a remote is not flagged as unique.

    A remote repo is set up with a branch pointing at a commit. A local clone
    fetches it, creating a remote-tracking ref (refs/remotes/origin/feature).
    A worktree is then created in the clone; the commit it would carry is also
    reachable from the remote-tracking ref, so it is protected and not flagged.
    """
    # Set up a remote repo (non-bare, so it has a working tree) with a commit.
    remote = tmp_path / "remote"
    remote.mkdir()
    _git(remote, "init", "-b", "main")
    _git(remote, "config", "user.email", "test@example.com")
    _git(remote, "config", "user.name", "Test User")
    (remote / "file.txt").write_text("hello\n", encoding="utf-8")
    _git(remote, "add", "file.txt")
    _git(remote, "commit", "-m", "initial", "--no-gpg-sign")
    _git(remote, "branch", "feature")

    # Clone the remote to create a local repo with a remote-tracking ref.
    clone = tmp_path / "clone"
    _git(remote, "clone", str(remote), str(clone))
    _git(clone, "config", "user.email", "test@example.com")
    _git(clone, "config", "user.name", "Test User")

    # The clone's default branch (main) is reachable from the remote-tracking
    # ref refs/remotes/origin/main, so a worktree at its tip has no unique commits.
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "clone"
    _git(clone, "worktree", "add", "--detach", str(wt), "main")

    problems = space.check_space_gate(spaces_root, "my-space")

    # The commit is on the remote (via the remote-tracking ref), so it is not unique.
    assert not any("unique commits" in p for p in problems)


def test_gate_does_not_flag_commit_shared_with_other_worktree(spaces_root, source_repo):
    """A commit that is the HEAD of another worktree is not flagged as unique.

    Two worktrees are created from the same source repo, both at the same
    commit. The commit is reachable from the other worktree's HEAD, so it is
    protected.
    """
    space.create_space(spaces_root, "my-space")
    wt1 = spaces_root / "my-space" / "wt1"
    wt2 = spaces_root / "my-space" / "wt2"
    _git(source_repo, "worktree", "add", "--detach", str(wt1), "main")
    _git(source_repo, "worktree", "add", "--detach", str(wt2), "main")

    problems = space.check_space_gate(spaces_root, "my-space")

    # Both worktrees are at the same commit, which is protected by the other
    # worktree's HEAD.
    assert not any("unique commits" in p for p in problems)


def test_gate_flags_unique_commits_when_source_repo_unreachable(spaces_root, source_repo, tmp_path):
    """When the source repo is unreachable, the worktree is conservatively flagged.

    A worktree is created from the source repo, then the source repo is
    deleted. The worktree's ``.git`` gitfile points at a nonexistent path, so
    git cannot run in the worktree. The gate conservatively treats the
    worktree as having unique commits.
    """
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "source"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")

    # Delete the source repo, so the gitfile points at a nonexistent path.
    shutil.rmtree(source_repo)

    problems = space.check_space_gate(spaces_root, "my-space")

    # Both the dirty check and the unique commits check fail conservatively.
    assert any("uncommitted changes" in p for p in problems)
    assert any("unique commits" in p for p in problems)


def test_gate_reports_multiple_worktrees(spaces_root, source_repo):
    """When multiple worktrees have problems, each is reported."""
    space.create_space(spaces_root, "my-space")
    wt1 = spaces_root / "my-space" / "wt1"
    wt2 = spaces_root / "my-space" / "wt2"
    _git(source_repo, "worktree", "add", "--detach", str(wt1), "main")
    _git(source_repo, "worktree", "add", "--detach", str(wt2), "main")

    # Make wt1 dirty.
    (wt1 / "file.txt").write_text("modified\n", encoding="utf-8")
    # Make wt2 have a unique commit.
    (wt2 / "new.txt").write_text("unique\n", encoding="utf-8")
    _git(wt2, "add", "new.txt")
    _git(wt2, "commit", "-m", "unique commit", "--no-gpg-sign")

    problems = space.check_space_gate(spaces_root, "my-space")

    # Both worktrees are reported.
    assert any("wt1" in p and "uncommitted changes" in p for p in problems)
    assert any("wt2" in p and "unique commits" in p for p in problems)
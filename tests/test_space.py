"""Unit tests for space name validation, the deletion gate, the teardown
mechanism, and the unmanaged-directory error handling (change tasks 2.3, 3.3,
5.2).

The name-validation tests use plain string arguments only; no filesystem
access happens there. The gate-checking, teardown, and error-handling tests use
throwaway directories and temporary git repositories under tmp_path, so the
real ~/workspace/spaces is never touched.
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


# ---------------------------------------------------------------------------
# Teardown mechanism (change task 3.3)
#
# The tests below create real temporary git repositories under tmp_path and use
# a throwaway spaces root, so the real ~/workspace/spaces is never touched.
# ---------------------------------------------------------------------------


def test_teardown_removes_worktree_directory(spaces_root, source_repo):
    """A successful teardown removes the worktree directory and the space."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "wt"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")

    space.teardown_space(spaces_root, "my-space")

    assert not wt.exists()
    assert not (spaces_root / "my-space").exists()


def test_teardown_cleans_git_metadata(spaces_root, source_repo):
    """A successful teardown cleans up git's internal worktree tracking."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "wt"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")

    space.teardown_space(spaces_root, "my-space")

    # The worktree no longer appears in the source repo's worktree list.
    assert str(wt) not in _git(source_repo, "worktree", "list")
    # The worktree's git metadata under the source repo is gone.
    assert not (source_repo / ".git" / "worktrees" / "wt").exists()


def test_teardown_removes_metadata_file_and_free_form_files(spaces_root, source_repo):
    """A successful teardown removes space.yaml and any free-form content."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "wt"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (spaces_root / "my-space" / "notes.txt").write_text("notes\n", encoding="utf-8")

    space.teardown_space(spaces_root, "my-space")

    assert not (spaces_root / "my-space" / "space.yaml").exists()
    assert not (spaces_root / "my-space" / "notes.txt").exists()
    assert not (spaces_root / "my-space").exists()


def test_teardown_with_no_worktrees_removes_space(spaces_root):
    """A space with no worktrees is removed entirely."""
    space.create_space(spaces_root, "my-space")

    space.teardown_space(spaces_root, "my-space")

    assert not (spaces_root / "my-space").exists()


def test_teardown_force_removes_dirty_worktree(spaces_root, source_repo):
    """With force, a dirty worktree is removed (git worktree remove --force)."""
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "wt"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")
    (wt / "file.txt").write_text("modified\n", encoding="utf-8")

    space.teardown_space(spaces_root, "my-space", force=True)

    assert not wt.exists()
    assert not (spaces_root / "my-space").exists()


def test_teardown_falls_back_to_rmtree_when_source_repo_gone(spaces_root, source_repo):
    """When the source repo is gone, the worktree directory is rmtree'd.

    The worktree's ``.git`` gitfile points at the (now deleted) source repo, so
    ``git worktree remove`` cannot run; the teardown falls back to recursive
    deletion of the worktree directory, then removes the space directory.
    """
    space.create_space(spaces_root, "my-space")
    wt = spaces_root / "my-space" / "wt"
    _git(source_repo, "worktree", "add", "--detach", str(wt), "main")

    # Delete the source repo, so the gitfile points at a nonexistent path.
    shutil.rmtree(source_repo)

    space.teardown_space(spaces_root, "my-space")

    # The worktree directory and the space directory are both gone (fallback).
    assert not wt.exists()
    assert not (spaces_root / "my-space").exists()


def test_teardown_nonexistent_space_raises(spaces_root):
    """A missing space directory produces a one-line ValueError."""
    with pytest.raises(ValueError, match="does not exist"):
        space.teardown_space(spaces_root, "no-such-space")


def test_teardown_multiple_worktrees(spaces_root, source_repo):
    """All worktrees under the space are removed."""
    space.create_space(spaces_root, "my-space")
    wt1 = spaces_root / "my-space" / "wt1"
    wt2 = spaces_root / "my-space" / "wt2"
    _git(source_repo, "worktree", "add", "--detach", str(wt1), "main")
    _git(source_repo, "worktree", "add", "--detach", str(wt2), "main")

    space.teardown_space(spaces_root, "my-space")

    assert not wt1.exists()
    assert not wt2.exists()
    assert not (spaces_root / "my-space").exists()


# ---------------------------------------------------------------------------
# Unmanaged-directory error handling (change task 5.2)
#
# The tests below use throwaway directories under tmp_path, so the real
# ~/workspace/spaces is never touched.
# ---------------------------------------------------------------------------


def test_validate_managed_space_recognizes_directory_with_metadata(spaces_root):
    """A directory containing space.yaml is a managed space: validation passes."""
    space.create_space(spaces_root, "my-space")

    assert space.validate_managed_space(spaces_root, "my-space") is None


def test_validate_managed_space_rejects_directory_without_metadata(spaces_root):
    """A directory without space.yaml is reported as not a managed space."""
    unmanaged = spaces_root / "plain-dir"
    unmanaged.mkdir()

    with pytest.raises(ValueError, match="is not a managed space"):
        space.validate_managed_space(spaces_root, "plain-dir")


def test_validate_managed_space_reports_missing_directory(spaces_root):
    """A directory that does not exist produces a 'does not exist' error."""
    with pytest.raises(ValueError, match="does not exist"):
        space.validate_managed_space(spaces_root, "no-such-space")


def test_validate_managed_space_error_message_is_one_line(spaces_root):
    """The error message is a single line naming the space."""
    unmanaged = spaces_root / "plain-dir"
    unmanaged.mkdir()

    with pytest.raises(ValueError) as excinfo:
        space.validate_managed_space(spaces_root, "plain-dir")

    message = str(excinfo.value)
    assert message == "space 'plain-dir' is not a managed space"
    assert "\n" not in message


def test_validate_managed_space_leaves_unmanaged_directory_untouched(spaces_root):
    """Failed validation removes nothing and creates nothing."""
    unmanaged = spaces_root / "plain-dir"
    unmanaged.mkdir()
    (unmanaged / "notes.txt").write_text("notes\n", encoding="utf-8")

    with pytest.raises(ValueError):
        space.validate_managed_space(spaces_root, "plain-dir")

    # The directory is untouched: its contents remain, and no space.yaml was
    # created as a side effect.
    assert unmanaged.is_dir()
    assert (unmanaged / "notes.txt").read_text(encoding="utf-8") == "notes\n"
    assert not (unmanaged / space.METADATA_FILE).exists()


def test_validate_managed_space_missing_directory_creates_nothing(spaces_root):
    """A failed validation for a missing space creates nothing under the root."""
    with pytest.raises(ValueError):
        space.validate_managed_space(spaces_root, "no-such-space")

    assert list(spaces_root.iterdir()) == []


def test_validate_managed_space_rejects_file_as_space(spaces_root):
    """A path that is a file is not a space directory."""
    (spaces_root / "plain-file").write_text("not a space\n", encoding="utf-8")

    with pytest.raises(ValueError, match="does not exist"):
        space.validate_managed_space(spaces_root, "plain-file")
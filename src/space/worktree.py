"""Worktree management: add, list, remove, and clean worktrees within a space."""

import os
import subprocess
from pathlib import Path


#: Prefix stripped from the ``git symbolic-ref refs/remotes/origin/HEAD``
#: output to obtain the default branch name.
_REMOTE_REF_PREFIX = "refs/remotes/origin/"

#: Local branches tried, in order, when the repository has no remote default
#: branch configured (``refs/remotes/origin/HEAD`` unset).
_FALLBACK_BRANCHES = ("main", "master")


def _run_git(repo_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run a git command inside the given repository and return the result.

    The command runs with an explicit argument list (never a shell); its
    output is captured. This helper does not raise on a non-zero exit code:
    callers that must distinguish "the command failed" from "the command
    succeeded" check ``returncode`` themselves.

    Raises:
        OSError: If git could not be executed at all (e.g., the ``git``
            binary is missing).
    """
    try:
        return subprocess.run(
            ["git", "-C", str(repo_path), *args],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise OSError(f"could not execute git: {exc}") from exc


def _git_error(args: tuple[str, ...], completed: subprocess.CompletedProcess[str]) -> str:
    """Build a one-line error message from a failed git command."""
    detail = (completed.stderr or completed.stdout or "").strip()
    command = "git " + " ".join(args)
    if detail:
        return f"{command} failed: {detail}"
    return f"{command} failed with exit code {completed.returncode}"


def _is_git_repo(repo_path: Path) -> bool:
    """Return True if the path is the root of a git repository.

    Runs ``git rev-parse --git-dir`` scoped to the directory. The command
    succeeds only when the path resolves to a git repository (a ``.git``
    directory, a ``.git`` file for a linked worktree, or a bare repository).
    """
    completed = _run_git(repo_path, "rev-parse", "--git-dir")
    return completed.returncode == 0


def _detect_default_branch(repo_path: Path) -> str:
    """Detect the default branch of the given repository.

    Uses ``git symbolic-ref refs/remotes/origin/HEAD`` to find the remote's
    default branch. Returns the branch name (e.g., ``main`` or ``master``).

    When the remote default branch is not set (the repository has no
    ``origin`` remote, or ``origin/HEAD`` was never established), the
    detection falls back to the local branches ``main`` then ``master``,
    preferring whichever exists. This matches the design's risk mitigation:
    "fall back to a default branch name (e.g., ``main``), or fail with a
    clear error."

    Raises:
        ValueError: If the default branch cannot be detected.
    """
    completed = _run_git(repo_path, "symbolic-ref", "refs/remotes/origin/HEAD")
    if completed.returncode == 0:
        ref = completed.stdout.strip()
        if ref.startswith(_REMOTE_REF_PREFIX):
            branch = ref[len(_REMOTE_REF_PREFIX):]
            if branch:
                return branch

    for candidate in _FALLBACK_BRANCHES:
        probe = _run_git(repo_path, "show-ref", "--verify", "--quiet", f"refs/heads/{candidate}")
        if probe.returncode == 0:
            return candidate

    raise ValueError(
        f"cannot detect default branch in {repo_path}: no remote default branch "
        "and no local 'main' or 'master' branch"
    )


def _resolve_branch_commit(repo_path: Path, branch: str) -> str:
    """Resolve a branch name to the commit it points to.

    Tries the local branch first, then the remote-tracking ref. Returns the
    full commit hash.

    Raises:
        ValueError: If the branch does not exist in the repository.
    """
    for ref in (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"):
        completed = _run_git(repo_path, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
        if completed.returncode == 0:
            return completed.stdout.strip()

    raise ValueError(f"branch {branch!r} does not exist in {repo_path}")


def _discover_worktrees(space_path: Path) -> list[Path]:
    """Discover worktree directories under the given space.

    Returns the first-level subdirectories of the space that are git
    worktrees, sorted alphabetically by name. A directory counts as a
    worktree when its ``.git`` entry is a *file* -- the gitfile that
    ``git worktree add`` writes, pointing at the main repository's git
    directory. A standalone repository has a ``.git`` *directory* instead,
    so it is not a worktree and is not listed. Hidden directories (names
    starting with ``.``) and files are ignored.
    """
    try:
        children = sorted(space_path.iterdir(), key=lambda child: child.name)
    except (FileNotFoundError, NotADirectoryError):
        # The caller validates the space directory exists; this only happens
        # if the directory is removed between validation and iteration.
        return []

    return [
        child
        for child in children
        if child.is_dir() and not child.name.startswith(".") and (child / ".git").is_file()
    ]


def _current_branch(wt_path: Path) -> str:
    """Return the branch the worktree is on, or ``"(detached)"`` when detached.

    Uses ``git rev-parse --abbrev-ref HEAD``: on a detached HEAD this command
    prints the literal ``HEAD``, which is mapped to ``(detached)``.
    """
    completed = _run_git(wt_path, "rev-parse", "--abbrev-ref", "HEAD")
    if completed.returncode != 0:
        raise OSError(_git_error(("rev-parse", "--abbrev-ref", "HEAD"), completed))
    branch = completed.stdout.strip()
    if branch == "HEAD":
        return "(detached)"
    return branch


def _short_head_commit(wt_path: Path) -> str:
    """Return the short hash of the worktree's HEAD commit."""
    completed = _run_git(wt_path, "rev-parse", "--short", "HEAD")
    if completed.returncode != 0:
        raise OSError(_git_error(("rev-parse", "--short", "HEAD"), completed))
    return completed.stdout.strip()


def add_worktree(root: Path, space_name: str, source_repo: Path, worktree_name: str | None = None) -> Path:
    """Add a worktree from the source repository to the space.

    Creates a worktree at ``<root>/<space_name>/<worktree_name>`` from the
    source repository, parked in a detached state pointing to the latest commit
    of the default branch.

    Args:
        root: The spaces root directory.
        space_name: The name of the space to add the worktree to.
        source_repo: The path to the source repository.
        worktree_name: The name of the worktree directory (default: source repo
            basename).

    Returns:
        The path of the created worktree directory.

    Raises:
        ValueError: If the source repository is invalid or the worktree name is
            invalid.
        OSError: If the worktree cannot be created.
    """
    source = Path(source_repo)

    if not source.is_dir():
        raise ValueError(f"source repository is not a directory: {source}")

    if not _is_git_repo(source):
        raise ValueError(f"source repository is not a git repository: {source}")

    if worktree_name is None:
        worktree_name = source.name
        if worktree_name.endswith(".git"):
            worktree_name = worktree_name[: -len(".git")]

    if not worktree_name or worktree_name in (".", "..") or "/" in worktree_name or os.sep in worktree_name:
        raise ValueError(f"invalid worktree name: {worktree_name!r}")

    space_dir = root / space_name
    if not space_dir.is_dir():
        raise ValueError(f"space {space_name!r} does not exist")

    target = space_dir / worktree_name
    if target.exists():
        raise FileExistsError(f"worktree directory already exists: {target}")

    branch = _detect_default_branch(source)
    commit = _resolve_branch_commit(source, branch)

    target_arg = target if target.is_absolute() else Path.cwd() / target
    completed = _run_git(source, "worktree", "add", "--detach", str(target_arg), commit)
    if completed.returncode != 0:
        raise OSError(_git_error(("worktree", "add", "--detach", str(target_arg), commit), completed))

    return target


def list_worktrees(root: Path, space_name: str) -> list[tuple[str, str, str]]:
    """List all worktrees in the space.

    Returns a list of ``(name, branch, commit)`` tuples, where ``name`` is the
    worktree directory name, ``branch`` is the branch the worktree is on (or
    ``"(detached)"`` if in a detached state), and ``commit`` is the short
    commit hash.

    Raises:
        ValueError: If the space directory does not exist.
        OSError: If the space directory cannot be read or git fails.
    """
    space_dir = root / space_name
    if not space_dir.is_dir():
        raise ValueError(f"space {space_name!r} does not exist")

    entries: list[tuple[str, str, str]] = []
    for wt_dir in _discover_worktrees(space_dir):
        entries.append((wt_dir.name, _current_branch(wt_dir), _short_head_commit(wt_dir)))
    return entries


def remove_worktree(root: Path, space_name: str, worktree_path: Path) -> None:
    """Remove a worktree from the space.

    Deletes the worktree directory and cleans up git's internal tracking
    (the worktree's git metadata under the source repo's ``.git/worktrees``).

    The git command runs with the worktree itself as the repository context
    (``git -C <worktree_path> worktree remove <worktree_path>``). The space
    directory is not a git repository, so the command cannot run from there;
    the worktree's own ``.git`` gitfile provides the repository context that
    ``git worktree remove`` needs.

    Args:
        root: The spaces root directory.
        space_name: The name of the space to remove the worktree from.
        worktree_path: The path to the worktree to remove.

    Raises:
        ValueError: If the space does not exist or the worktree path is
            invalid (missing, not a directory, or not inside the space).
        OSError: If the worktree cannot be removed (e.g., it has uncommitted
            changes, which ``git worktree remove`` refuses without ``--force``).
    """
    space_dir = root / space_name
    if not space_dir.is_dir():
        raise ValueError(f"space {space_name!r} does not exist")

    wt_path = Path(worktree_path)
    if not wt_path.is_absolute():
        wt_path = Path.cwd() / wt_path

    if not wt_path.exists():
        raise ValueError(f"worktree {worktree_path} does not exist")

    if not wt_path.is_dir():
        raise ValueError(f"worktree path is not a directory: {worktree_path}")

    # The worktree must be a first-level subdirectory of the space; reject
    # paths outside the space so `git worktree remove` cannot delete
    # arbitrary directories.
    try:
        wt_path.relative_to(space_dir)
    except ValueError:
        raise ValueError(f"worktree path is not inside the space: {worktree_path}")

    completed = _run_git(wt_path, "worktree", "remove", str(wt_path))
    if completed.returncode != 0:
        raise OSError(_git_error(("worktree", "remove", str(wt_path)), completed))


def _list_local_branches(repo_path: Path) -> list[str]:
    """Enumerate the local branches of the repository, sorted alphabetically.

    Uses ``git for-each-ref`` scoped to ``refs/heads/`` so only local branches
    are listed (remote-tracking refs and tags are ignored). Branch names with
    embedded slashes (``feature/foo``) are reported in full.

    Raises:
        OSError: If the git command fails.
    """
    completed = _run_git(repo_path, "for-each-ref", "--format=%(refname:short)", "refs/heads/")
    if completed.returncode != 0:
        raise OSError(
            _git_error(("for-each-ref", "--format=%(refname:short)", "refs/heads/"), completed)
        )
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def _is_branch_in_base(repo_path: Path, branch: str, base: str) -> bool:
    """Return True if every commit on ``branch`` is contained in ``base``.

    A branch is "in the base" when its tip is an ancestor of (or equal to) the
    base commit, i.e. ``git merge-base --is-ancestor <branch> <base>`` exits 0.
    Such a branch carries no unique commits, so deleting it loses nothing.
    """
    completed = _run_git(repo_path, "merge-base", "--is-ancestor", branch, base)
    return completed.returncode == 0


def clean_worktree(root: Path, space_name: str, worktree_path: Path, prune_branches: bool = False) -> None:
    """Clean up a worktree, resetting it to its freshly created state.

    A freshly created worktree (see :func:`add_worktree`) is parked in a
    detached state pointing to the latest commit of the default branch. This
    function restores that state: it aborts if the worktree has uncommitted
    changes, then resets the worktree to a detached HEAD at the default
    branch's latest commit. With ``prune_branches`` it additionally deletes
    local branches whose commits are all contained in the base, after
    verifying that each such branch is in the base before deleting it.

    The reset runs ``git checkout --detach <commit>`` with the worktree itself
    as the repository context (``git -C <worktree_path>``), so the command
    operates on the worktree's own HEAD and index. Branch detection and
    resolution run against the same repository the worktree belongs to: since
    refs are shared across all worktrees of a repository, running the existing
    detection helpers with the worktree path as the repository context yields
    the same default branch and tip as running them in the main checkout.

    Args:
        root: The spaces root directory.
        space_name: The name of the space to clean the worktree in.
        worktree_path: The path to the worktree to clean.
        prune_branches: If True, delete local branches whose commits are all
            contained in the base (the default branch's latest commit), after
            verifying each branch is in the base before deleting it. The
            default branch itself and branches checked out in any worktree are
            never deleted.

    Raises:
        ValueError: If the space does not exist, the worktree path is invalid
            (missing, not a directory, or not inside the space), or the
            worktree has uncommitted changes.
        OSError: If the worktree cannot be cleaned (e.g., a git command fails,
            or a branch is checked out in a worktree and git refuses to delete
            it).
    """
    space_dir = root / space_name
    if not space_dir.is_dir():
        raise ValueError(f"space {space_name!r} does not exist")

    wt_path = Path(worktree_path)
    if not wt_path.is_absolute():
        wt_path = Path.cwd() / wt_path

    if not wt_path.exists():
        raise ValueError(f"worktree {worktree_path} does not exist")

    if not wt_path.is_dir():
        raise ValueError(f"worktree path is not a directory: {worktree_path}")

    # The worktree must be a first-level subdirectory of the space; reject
    # paths outside the space so the reset cannot touch arbitrary directories.
    try:
        wt_path.relative_to(space_dir)
    except ValueError:
        raise ValueError(f"worktree path is not inside the space: {worktree_path}")

    # Abort before touching anything if the worktree has uncommitted changes.
    # ``git status --porcelain`` lists modified and untracked files; empty
    # output means the working tree is clean.
    status = _run_git(wt_path, "status", "--porcelain")
    if status.returncode != 0:
        raise OSError(_git_error(("status", "--porcelain"), status))
    if status.stdout.strip():
        raise ValueError(f"worktree has uncommitted changes: {wt_path}")

    # The base is the latest commit of the default branch -- the same commit
    # ``worktree-add`` parks a freshly created worktree on.
    branch = _detect_default_branch(wt_path)
    commit = _resolve_branch_commit(wt_path, branch)

    # Reset the worktree to a detached state pointing at the base, exactly the
    # freshly created state. The working tree is clean (checked above), so the
    # checkout cannot lose any work.
    completed = _run_git(wt_path, "checkout", "--detach", commit)
    if completed.returncode != 0:
        raise OSError(_git_error(("checkout", "--detach", commit), completed))

    if not prune_branches:
        return

    # Delete local branches whose commits are all contained in the base. The
    # default branch itself is never deleted, and branches checked out in any
    # worktree are refused by git (surfaced as an error below).
    for name in _list_local_branches(wt_path):
        if name == branch:
            continue
        if not _is_branch_in_base(wt_path, name, commit):
            # The branch carries commits not in the base; keep it.
            continue
        deleted = _run_git(wt_path, "branch", "-d", name)
        if deleted.returncode != 0:
            raise OSError(_git_error(("branch", "-d", name), deleted))

"""Worktree management: add, list, remove, and clean worktrees within a space."""

import subprocess
from pathlib import Path


def _detect_default_branch(repo_path: Path) -> str:
    """Detect the default branch of the given repository.

    Uses ``git symbolic-ref refs/remotes/origin/HEAD`` to find the remote's
    default branch. Returns the branch name (e.g., ``main`` or ``master``).

    Raises:
        ValueError: If the default branch cannot be detected.
    """
    raise NotImplementedError


def _discover_worktrees(space_path: Path) -> list[Path]:
    """Discover worktree directories under the given space.

    Returns a list of worktree paths under the space directory. Worktrees are
    first-level subdirectories of the space, excluding hidden directories and
    files.

    Raises:
        OSError: If the space directory cannot be read.
    """
    raise NotImplementedError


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
    raise NotImplementedError


def list_worktrees(root: Path, space_name: str) -> list[tuple[str, str, str]]:
    """List all worktrees in the space.

    Returns a list of ``(name, branch, commit)`` tuples, where ``name`` is the
    worktree directory name, ``branch`` is the branch the worktree is on (or
    ``"(detached)"`` if in a detached state), and ``commit`` is the short
    commit hash.

    Raises:
        OSError: If the space directory cannot be read.
    """
    raise NotImplementedError


def remove_worktree(root: Path, space_name: str, worktree_path: Path) -> None:
    """Remove a worktree from the space.

    Deletes the worktree directory and cleans up git's internal tracking.

    Args:
        root: The spaces root directory.
        space_name: The name of the space to remove the worktree from.
        worktree_path: The path to the worktree to remove.

    Raises:
        ValueError: If the worktree path is invalid.
        OSError: If the worktree cannot be removed.
    """
    raise NotImplementedError


def clean_worktree(root: Path, space_name: str, worktree_path: Path, prune_branches: bool = False) -> None:
    """Clean up a worktree, resetting it to its freshly created state.

    Checks for uncommitted changes and aborts if any are found. Optionally
    prunes branches after verifying every commit is in the base.

    Args:
        root: The spaces root directory.
        space_name: The name of the space to clean the worktree in.
        worktree_path: The path to the worktree to clean.
        prune_branches: If True, prune branches after verifying every commit is
            in the base.

    Raises:
        ValueError: If the worktree path is invalid or the worktree has
            uncommitted changes.
        OSError: If the worktree cannot be cleaned.
    """
    raise NotImplementedError
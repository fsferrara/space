"""Space operations: name validation, creation, listing, gate checking, teardown, and space.yaml handling."""

import re
import shutil
import subprocess
from pathlib import Path

#: Allowed space names: the first character must be alphanumeric; subsequent
#: characters may also be hyphens and underscores. Whitespace and path
#: separators are rejected.
NAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]*$"

#: Name of the metadata file that marks a directory as a managed space.
METADATA_FILE = "space.yaml"

_NAME_RE = re.compile(NAME_PATTERN)


def validate_space_name(name: str) -> None:
    """Validate a space name, raising ``ValueError`` when it is invalid.

    A name is valid when it matches ``NAME_PATTERN``; any other name --
    including one containing whitespace, a path separator, a leading
    hyphen/underscore, or an empty string -- is rejected with a one-line
    error naming the allowed pattern.

    This only validates the string; nothing is created or touched on disk.
    """
    if not _NAME_RE.fullmatch(name):
        raise ValueError(f"invalid space name {name!r}: must match {NAME_PATTERN}")


def create_space(root: Path, name: str) -> Path:
    """Create the space directory ``<root>/<name>`` with its metadata file.

    The spaces root (including missing parents) is created when needed. The
    space directory is created only when nothing with that name exists under
    the root; when the target already exists this raises ``FileExistsError``
    without creating or touching anything.

    ``space.yaml`` is written with ``space: <name>`` as its first line and is
    never parsed back (the metadata schema is deliberately open).

    Returns the path of the created space directory.
    """
    validate_space_name(name)

    root.mkdir(parents=True, exist_ok=True)

    target = root / name
    if target.exists():
        raise FileExistsError(f"space {name!r} already exists: {target}")

    target.mkdir()
    (target / METADATA_FILE).write_text(f"space: {name}\n", encoding="utf-8")
    return target


def list_spaces(root: Path) -> list[tuple[str, bool]]:
    """List the spaces under the spaces root as ``(name, is_managed)`` pairs.

    Each direct child directory of the root is a space. A space is
    ``managed`` when the directory contains a ``space.yaml`` metadata file
    and ``unmanaged`` otherwise. Files and hidden directories (names
    starting with ``.``) are ignored, and symlinks are treated as ordinary
    directory entries.

    Returns the pairs sorted alphabetically by name. A missing root -- or a
    root that is not a directory -- has no child directories to list, so an
    empty list is returned for those cases; this never raises.
    """
    try:
        children = sorted(root.iterdir(), key=lambda child: child.name)
    except (FileNotFoundError, NotADirectoryError):
        # A missing spaces root (or a path that is not a directory) simply has
        # no child directories to list.
        return []

    return [
        (child.name, (child / METADATA_FILE).is_file())
        for child in children
        if child.is_dir() and not child.name.startswith(".")
    ]


def validate_managed_space(root: Path, space_name: str) -> None:
    """Validate that ``<root>/<space_name>`` is a managed space.

    A directory is a managed space when it exists and contains a ``space.yaml``
    metadata file. Raises ``ValueError`` otherwise: a missing directory is
    reported as ``does not exist``, and an existing directory without
    ``space.yaml`` as ``is not a managed space``.

    This only validates; nothing is created, modified, or removed.
    """
    space_dir = root / space_name
    if not space_dir.is_dir():
        raise ValueError(f"space {space_name!r} does not exist")
    if not (space_dir / METADATA_FILE).is_file():
        raise ValueError(f"space {space_name!r} is not a managed space")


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


def _worktree_has_uncommitted_changes(wt_path: Path) -> bool:
    """Return True if the worktree has uncommitted changes.

    "Uncommitted changes" means any entry ``git status --porcelain`` would
    report: staged modifications, unstaged modifications, and untracked
    files. An empty ``git status --porcelain`` output means the working tree
    is clean.

    If the git command cannot run -- most importantly when the ``.git``
    gitfile points at a nonexistent source repository, so git cannot run at
    all -- the worktree's state cannot be verified and it is conservatively
    treated as dirty (the safe-side default: a worktree we cannot inspect is
    not assumed to be clean).
    """
    status = _run_git(wt_path, "status", "--porcelain")
    if status.returncode != 0:
        # Git could not run in this worktree (e.g. the .git gitfile points at
        # a missing source repository). The state cannot be verified, so the
        # worktree is conservatively treated as dirty.
        return True
    return bool(status.stdout.strip())


def _protected_refs(wt_path: Path) -> list[str] | None:
    """Return the ref names whose tips protect commits from deletion.

    A commit is "protected" (would not be lost by deleting a worktree) when
    it is reachable from any local branch, any remote-tracking ref, or the
    HEAD of any other worktree. This returns the branch and remote-tracking
    ref names; the HEADs of other worktrees are collected separately by the
    caller (they are commits, not refs, and must be excluded from this
    worktree's own HEAD).

    Returns None if the git commands could not be run, so the caller can
    conservatively treat the worktree as having unique commits.
    """
    refs: list[str] = []

    branches = _run_git(wt_path, "for-each-ref", "--format=%(refname)", "refs/heads/")
    if branches.returncode != 0:
        return None
    refs.extend(line.strip() for line in branches.stdout.splitlines() if line.strip())

    remotes = _run_git(wt_path, "for-each-ref", "--format=%(refname)", "refs/remotes/")
    if remotes.returncode != 0:
        return None
    refs.extend(line.strip() for line in remotes.stdout.splitlines() if line.strip())

    return refs


def _other_worktree_heads(wt_path: Path) -> list[str] | None:
    """Return the HEAD commits of all worktrees except the one at ``wt_path``.

    A commit that is the HEAD of another worktree is protected: deleting this
    worktree would not orphan it, because the other worktree still references
    it.

    Returns None if the git command could not be run, so the caller can
    conservatively treat the worktree as having unique commits.
    """
    listing = _run_git(wt_path, "worktree", "list", "--porcelain")
    if listing.returncode != 0:
        return None

    heads: list[str] = []
    current_path: str | None = None
    for line in listing.stdout.splitlines():
        if line.startswith("worktree "):
            current_path = line[len("worktree ") :].strip()
        elif line.startswith("HEAD "):
            sha = line[len("HEAD ") :].strip()
            # Skip this worktree's own HEAD: it is the reference point for the
            # uniqueness check, not a protection for it.
            if current_path is not None and Path(current_path).resolve() == Path(wt_path).resolve():
                current_path = None
                continue
            if current_path is not None:
                heads.append(sha)

    return heads


def _worktree_has_unique_commits(wt_path: Path) -> bool:
    """Return True if the worktree's HEAD has commits that would be lost.

    "Unique" means "would be lost if deleted": a commit is unique when some
    commit reachable from the worktree's HEAD is not reachable from any
    branch, remote-tracking ref, or other worktree's HEAD. Deleting this
    worktree would orphan those commits (git GCs them eventually).

    This is NOT "HEAD is strictly ahead of base": a commit that already exists
    safely in a branch or remote is not flagged, so the gate has no false
    positives.

    If the git commands cannot run -- most importantly when the ``.git``
    gitfile points at a nonexistent source repository -- the commits cannot be
    verified as reachable elsewhere and the worktree is conservatively
    reported as having unique commits (the safe-side default).
    """
    protected = _protected_refs(wt_path)
    if protected is None:
        # Git could not enumerate the refs; the state cannot be verified, so
        # conservatively treat the worktree as having unique commits.
        return True

    other_heads = _other_worktree_heads(wt_path)
    if other_heads is None:
        # Git could not enumerate the other worktrees; conservatively treat as
        # having unique commits.
        return True

    protected = protected + other_heads

    # A commit is unique when it is reachable from the worktree's HEAD but not
    # from any protected ref. ``git rev-list HEAD --not <refs>`` lists exactly
    # those commits; a non-empty result means the worktree has unique commits.
    unique = _run_git(wt_path, "rev-list", "HEAD", "--not", *protected)
    if unique.returncode != 0:
        # Git could not run the comparison; conservatively treat as unique.
        return True
    return bool(unique.stdout.strip())


def check_space_gate(root: Path, space_name: str) -> list[str]:
    """Check the deletion gate for a space; return the list of problems found.

    Discovers the worktrees under the space and checks each for uncommitted
    changes and unique commits (commits that would be lost if the worktree were
    deleted). Returns a list of one-line descriptions, one per problem; an
    empty list means the gate passes and the space can be deleted without
    ``--force``.

    This does not validate that the space exists or is managed; the caller
    (the CLI) is responsible for those checks. A missing space directory simply
    has no worktrees to check, so an empty list is returned for those cases.
    """
    space_dir = root / space_name
    problems: list[str] = []

    for wt_path in _discover_worktrees(space_dir):
        name = wt_path.name
        if _worktree_has_uncommitted_changes(wt_path):
            problems.append(f"worktree {name!r} has uncommitted changes")
        if _worktree_has_unique_commits(wt_path):
            problems.append(f"worktree {name!r} has unique commits")

    return problems


def _remove_worktree_directory(wt_path: Path, force: bool) -> None:
    """Remove a single worktree directory, cleaning up git metadata when possible.

    Runs ``git worktree remove`` with the worktree itself as the repository
    context (``git -C <worktree_path> worktree remove <worktree_path>``), so the
    command removes the worktree directory and cleans up the git metadata (the
    ``.git/worktrees/<name>`` entry inside the source repository).

    When the command fails -- most importantly when the source repository is
    gone, so the ``.git`` gitfile points at a nonexistent path and git cannot
    reach the repository to update its metadata -- falls back to recursive
    deletion of the worktree directory. The source repository's metadata becomes
    orphaned and is cleaned up later via ``git worktree prune``.

    Args:
        wt_path: The path of the worktree directory to remove.
        force: When True, ``--force`` is passed to ``git worktree remove`` so a
            dirty worktree does not block the removal.
    """
    args: list[str] = ["worktree", "remove"]
    if force:
        args.append("--force")
    args.append(str(wt_path))

    completed = _run_git(wt_path, *args)
    if completed.returncode == 0:
        return

    # ``git worktree remove`` failed (e.g. the source repository is gone, so the
    # .git gitfile points at a nonexistent path and git cannot run at all). Fall
    # back to recursive deletion of the worktree directory.
    shutil.rmtree(wt_path)


def teardown_space(root: Path, space_name: str, force: bool = False) -> None:
    """Tear a space down: remove its worktrees, then the space directory.

    Discovers the worktrees under the space and removes each one (via
    ``git worktree remove``, falling back to recursive deletion when the source
    repository is gone), then removes the space directory itself (``space.yaml``,
    free-form files/folders, and any leftovers).

    When ``force`` is True, ``--force`` is passed to ``git worktree remove`` so a
    dirty worktree does not block the teardown. This mirrors the ``--force`` flag
    of ``space delete``.

    Args:
        root: The spaces root directory.
        space_name: The name of the space to tear down.
        force: When True, passed through to ``git worktree remove``.

    Raises:
        ValueError: If the space directory does not exist.
        OSError: If the space directory cannot be removed.
    """
    space_dir = root / space_name
    if not space_dir.is_dir():
        raise ValueError(f"space {space_name!r} does not exist")

    for wt_path in _discover_worktrees(space_dir):
        _remove_worktree_directory(wt_path, force)

    shutil.rmtree(space_dir)
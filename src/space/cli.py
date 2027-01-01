"""CLI entry point: argparse setup and subcommand dispatch."""

import argparse
import importlib.metadata
import sys

from space import paths, space, worktree


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level argument parser with the shared option family."""
    parser = argparse.ArgumentParser(
        prog="space",
        description="Manage isolated code spaces for coding agents.",
    )
    parser.add_argument(
        "--spaces-root",
        metavar="PATH",
        default=None,
        help="root directory holding the spaces (default: $SPACES_ROOT or ~/workspace/spaces)",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    create = subparsers.add_parser("create", help="create a new space")
    create.add_argument("name", help="name of the space to create")

    subparsers.add_parser("list", help="list existing spaces")

    delete = subparsers.add_parser(
        "delete", help="tear a space down: remove its worktrees, then the space directory"
    )
    delete.add_argument("space", help="name of the space to delete")
    delete.add_argument(
        "--force",
        action="store_true",
        help="discard dirty work and unique detached commits",
    )

    subparsers.add_parser("version", help="print the CLI version")

    worktree_add = subparsers.add_parser("worktree-add", help="add a repository worktree to an existing space")
    worktree_add.add_argument("space", help="name of the space to add the worktree to")
    worktree_add.add_argument(
        "--source-repo",
        metavar="PATH",
        required=True,
        help="path to the source repository",
    )
    worktree_add.add_argument(
        "--name",
        metavar="NAME",
        default=None,
        help="checkout directory name (default: source repo basename)",
    )

    worktree_list = subparsers.add_parser("worktree-list", help="list all worktrees in an existing space")
    worktree_list.add_argument("space", help="name of the space to list worktrees from")

    worktree_remove = subparsers.add_parser("worktree-remove", help="remove a repository worktree from an existing space")
    worktree_remove.add_argument("space", help="name of the space to remove the worktree from")
    worktree_remove.add_argument(
        "--worktree",
        metavar="PATH",
        required=True,
        help="path or name of the worktree to remove",
    )

    worktree_clean = subparsers.add_parser("worktree-clean", help="tidy up an existing worktree")
    worktree_clean.add_argument("space", help="name of the space to clean the worktree in")
    worktree_clean.add_argument(
        "--worktree",
        metavar="PATH",
        required=True,
        help="path or name of the worktree to clean",
    )
    worktree_clean.add_argument(
        "--prune-branches",
        action="store_true",
        help="prune branches after verifying every commit is in the base",
    )

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "create":
        return _create(args)
    if args.command == "list":
        return _list(args)
    if args.command == "delete":
        return _delete(args)
    if args.command == "version":
        return _version(args)
    if args.command == "worktree-add":
        return _worktree_add(args)
    if args.command == "worktree-list":
        return _worktree_list(args)
    if args.command == "worktree-remove":
        return _worktree_remove(args)
    if args.command == "worktree-clean":
        return _worktree_clean(args)

    raise NotImplementedError(f"command '{args.command}' is not implemented yet")


def _create(args: argparse.Namespace) -> int:
    """Run the ``space create`` subcommand; returns the process exit code."""
    try:
        root = paths.resolve_spaces_root(args.spaces_root)
        space.validate_space_name(args.name)
        target = space.create_space(root, args.name)
    except (ValueError, OSError) as exc:
        # Expected failures (invalid name, existing space, filesystem
        # problems) produce a one-line message on stderr, never a stack
        # trace. FileExistsError (the "already exists" case) is an OSError.
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(target)
    return 0


def _list(args: argparse.Namespace) -> int:
    """Run the ``space list`` subcommand; returns the process exit code."""
    try:
        root = paths.resolve_spaces_root(args.spaces_root)
        entries = space.list_spaces(root)
    except OSError as exc:
        # Expected failures (filesystem problems such as an unreadable root)
        # produce a one-line message on stderr, never a stack trace.
        print(f"error: {exc}", file=sys.stderr)
        return 1

    for name, is_managed in entries:
        label = "managed" if is_managed else "unmanaged"
        print(f"{name} ({label})")
    return 0


def _delete(args: argparse.Namespace) -> int:
    """Run the ``space delete`` subcommand; returns the process exit code."""
    try:
        root = paths.resolve_spaces_root(args.spaces_root)
        space.validate_space_name(args.space)
        space.validate_managed_space(root, args.space)
        problems = space.check_space_gate(root, args.space)
        if problems and not args.force:
            # The gate found problems and --force was not given: abort with a
            # one-line message per problem on stderr, removing nothing.
            for problem in problems:
                print(f"error: {problem}", file=sys.stderr)
            return 1
        space.teardown_space(root, args.space, force=args.force)
    except (ValueError, OSError) as exc:
        # Expected failures (unmanaged space, gate problems, filesystem or git
        # problems) produce a one-line message on stderr, never a stack trace.
        print(f"error: {exc}", file=sys.stderr)
        return 1

    return 0


def _version(args: argparse.Namespace) -> int:
    """Run the ``space version`` subcommand; returns the process exit code."""
    print(importlib.metadata.version("space"))
    return 0


def _worktree_add(args: argparse.Namespace) -> int:
    """Run the ``space worktree-add`` subcommand; returns the process exit code."""
    try:
        root = paths.resolve_spaces_root(args.spaces_root)
        target = worktree.add_worktree(root, args.space, args.source_repo, args.name)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(target)
    return 0


def _worktree_list(args: argparse.Namespace) -> int:
    """Run the ``space worktree-list`` subcommand; returns the process exit code."""
    try:
        root = paths.resolve_spaces_root(args.spaces_root)
        entries = worktree.list_worktrees(root, args.space)
    except (ValueError, OSError) as exc:
        # Expected failures (missing space, filesystem or git problems)
        # produce a one-line message on stderr, never a stack trace.
        print(f"error: {exc}", file=sys.stderr)
        return 1

    for name, branch, commit in entries:
        print(f"{name} -> {branch} @ {commit}")
    return 0


def _worktree_remove(args: argparse.Namespace) -> int:
    """Run the ``space worktree-remove`` subcommand; returns the process exit code."""
    try:
        root = paths.resolve_spaces_root(args.spaces_root)
        worktree.remove_worktree(root, args.space, args.worktree)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    return 0


def _worktree_clean(args: argparse.Namespace) -> int:
    """Run the ``space worktree-clean`` subcommand; returns the process exit code."""
    try:
        root = paths.resolve_spaces_root(args.spaces_root)
        worktree.clean_worktree(root, args.space, args.worktree, args.prune_branches)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    return 0

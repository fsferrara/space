"""CLI entry point: argparse setup and subcommand dispatch."""

import argparse
import sys

from space import paths, space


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

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "create":
        return _create(args)
    if args.command == "list":
        return _list(args)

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
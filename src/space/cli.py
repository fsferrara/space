"""CLI entry point: argparse setup and subcommand dispatch."""

import argparse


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

    # Operation dispatch is wired in later tasks (2.1, 3.2, 4.1).
    raise NotImplementedError(f"command '{args.command}' is not implemented yet")

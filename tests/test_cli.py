"""Smoke tests for the space CLI scaffolding (change task 1.2).

Verifies the package imports, the parser builds, and the `create` and
`list` subcommands are registered. No filesystem access happens here.
"""

from space import cli


def test_build_parser_registers_create_subcommand():
    parser = cli.build_parser()
    args = parser.parse_args(["create", "my-space"])
    assert args.command == "create"
    assert args.name == "my-space"


def test_build_parser_registers_list_subcommand():
    parser = cli.build_parser()
    args = parser.parse_args(["list"])
    assert args.command == "list"

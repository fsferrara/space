"""Smoke tests for the space CLI scaffolding (change task 1.2).

Verifies the package imports, the parser builds, and the `create`, `list`,
and `version` subcommands are registered and dispatch correctly. The version
command only reads package metadata, so no filesystem access happens here and
the real ~/workspace/spaces is never touched.
"""

import importlib.metadata
import sys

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


def test_build_parser_registers_version_subcommand():
    parser = cli.build_parser()
    args = parser.parse_args(["version"])
    assert args.command == "version"


def test_cli_version_prints_package_metadata_version(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["space", "version"])

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == importlib.metadata.version("space") + "\n"
    assert captured.err == ""

"""Unit tests for space listing (change task 4.1).

Covers the spec scenarios for ``space list``: mixed managed/unmanaged
directories, a missing spaces root, plus file/hidden-directory filtering and
the CLI dispatch wiring. All filesystem tests use throwaway roots under
tmp_path; the real ~/workspace/spaces is never touched.
"""

import sys

import pytest

from space import cli, space


@pytest.fixture
def root(tmp_path):
    """An existing but empty throwaway spaces root under tmp_path."""
    path = tmp_path / "roots"
    path.mkdir()
    return path


def test_mixed_managed_and_unmanaged_directories_are_listed(root):
    (root / "alpha").mkdir()
    (root / "alpha" / space.METADATA_FILE).write_text("space: alpha\n", encoding="utf-8")
    (root / "beta").mkdir()  # no metadata file -> unmanaged

    entries = space.list_spaces(root)

    assert entries == [("alpha", True), ("beta", False)]


def test_entries_are_listed_in_alphabetical_order(root):
    for name in ("zeta", "alpha", "mid"):
        (root / name).mkdir()

    entries = space.list_spaces(root)

    assert [name for name, _ in entries] == ["alpha", "mid", "zeta"]


def test_missing_spaces_root_lists_nothing(tmp_path):
    missing = tmp_path / "no-such-root"

    entries = space.list_spaces(missing)

    assert entries == []


def test_existing_but_empty_root_lists_nothing(root):
    assert space.list_spaces(root) == []


def test_files_under_the_root_are_ignored(root):
    (root / "notes.txt").write_text("not a space\n", encoding="utf-8")
    (root / "alpha").mkdir()

    entries = space.list_spaces(root)

    assert entries == [("alpha", False)]


def test_hidden_directories_are_ignored(root):
    (root / ".hidden").mkdir()
    (root / ".git").mkdir()
    (root / "visible").mkdir()

    entries = space.list_spaces(root)

    assert entries == [("visible", False)]


def test_a_file_named_space_yaml_under_the_root_is_not_a_space(root):
    (root / space.METADATA_FILE).write_text("space: nope\n", encoding="utf-8")
    (root / "alpha").mkdir()

    entries = space.list_spaces(root)

    assert entries == [("alpha", False)]


def test_directory_with_an_empty_metadata_file_is_managed(root):
    (root / "alpha").mkdir()
    (root / "alpha" / space.METADATA_FILE).write_text("", encoding="utf-8")

    entries = space.list_spaces(root)

    assert entries == [("alpha", True)]


def test_cli_list_prints_labeled_entries_and_exits_zero(tmp_path, monkeypatch, capsys):
    (tmp_path / "alpha").mkdir()
    (tmp_path / "alpha" / space.METADATA_FILE).write_text("space: alpha\n", encoding="utf-8")
    (tmp_path / "beta").mkdir()

    monkeypatch.setattr(sys, "argv", ["space", "--spaces-root", str(tmp_path), "list"])

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == "alpha (managed)\nbeta (unmanaged)\n"
    assert captured.err == ""


def test_cli_list_missing_root_prints_nothing_and_succeeds(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["space", "--spaces-root", str(tmp_path / "missing"), "list"])

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == ""
    assert captured.err == ""


def test_cli_list_empty_root_prints_nothing(tmp_path, monkeypatch, capsys):
    empty = tmp_path / "empty-root"
    empty.mkdir()

    monkeypatch.setattr(sys, "argv", ["space", "--spaces-root", str(empty), "list"])

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == ""
    assert captured.err == ""
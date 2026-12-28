"""Unit tests for space creation (change task 3.2).

Covers the spec scenarios for ``space create``: successful creation and
idempotent-safe failure when the target directory already exists, plus the
CLI dispatch wiring. All filesystem tests use throwaway roots under
tmp_path; the real ~/workspace/spaces is never touched.
"""

import sys

import pytest

from space import cli, space


@pytest.fixture
def root(tmp_path):
    """A throwaway spaces root under tmp_path that does not exist yet."""
    return tmp_path / "roots"


def test_create_space_creates_directory_and_metadata(root):
    target = space.create_space(root, "my-space")

    assert target == root / "my-space"
    assert target.is_absolute()
    assert target.is_dir()

    metadata = target / space.METADATA_FILE
    assert metadata.is_file()
    lines = metadata.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "space: my-space"


def test_metadata_file_contains_exactly_the_space_line(root):
    space.create_space(root, "feature-auth")

    content = (root / "feature-auth" / "space.yaml").read_text(encoding="utf-8")
    assert content == "space: feature-auth\n"


def test_create_space_creates_missing_root_including_parents(tmp_path):
    root = tmp_path / "nested" / "roots"

    target = space.create_space(root, "my-space")

    assert root.is_dir()
    assert target.is_dir()
    assert (target / "space.yaml").read_text(encoding="utf-8").splitlines()[0] == "space: my-space"


def test_create_space_returns_path_of_created_directory(root):
    target = space.create_space(root, "my_space2")

    assert target == root / "my_space2"
    assert (target / "space.yaml").read_text(encoding="utf-8").splitlines()[0] == "space: my_space2"


def test_existing_directory_raises_and_leaves_it_untouched(root):
    existing = root / "my-space"
    existing.mkdir(parents=True)
    metadata = existing / "space.yaml"
    metadata.write_text("space: my-space\nother: original\n", encoding="utf-8")
    sentinel = existing / "worktree"
    sentinel.mkdir()

    with pytest.raises(FileExistsError):
        space.create_space(root, "my-space")

    # The existing directory and its metadata are untouched.
    assert metadata.read_text(encoding="utf-8") == "space: my-space\nother: original\n"
    assert sentinel.is_dir()
    # Nothing extra was created under the root.
    assert sorted(p.name for p in root.iterdir()) == ["my-space"]


def test_existing_unmanaged_directory_is_not_overwritten(root):
    existing = root / "my-space"
    existing.mkdir(parents=True)
    (existing / "notes.txt").write_text("keep me\n", encoding="utf-8")

    with pytest.raises(FileExistsError):
        space.create_space(root, "my-space")

    assert (existing / "notes.txt").read_text(encoding="utf-8") == "keep me\n"
    assert not (existing / "space.yaml").exists()
    assert sorted(p.name for p in root.iterdir()) == ["my-space"]


def test_invalid_name_raises_and_nothing_is_created(tmp_path):
    root = tmp_path / "roots"

    with pytest.raises(ValueError):
        space.create_space(root, "my space")

    assert not root.exists()


def test_cli_create_prints_path_and_exits_zero(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["space", "--spaces-root", str(tmp_path), "create", "my-space"])

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == f"{tmp_path}/my-space\n"
    assert captured.err == ""
    assert (tmp_path / "my-space" / "space.yaml").read_text(encoding="utf-8") == "space: my-space\n"


def test_cli_create_existing_space_fails_with_one_line_error(tmp_path, monkeypatch, capsys):
    (tmp_path / "my-space").mkdir()
    monkeypatch.setattr(sys, "argv", ["space", "--spaces-root", str(tmp_path), "create", "my-space"])

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    err = captured.err.strip()
    assert err
    assert "\n" not in err
    assert "already exists" in err


def test_cli_create_invalid_name_fails_with_one_line_error(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["space", "--spaces-root", str(tmp_path), "create", "my space"])

    exit_code = cli.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    err = captured.err.strip()
    assert err
    assert "\n" not in err
    assert "invalid space name" in err
    assert list(tmp_path.iterdir()) == []
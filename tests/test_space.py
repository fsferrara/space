"""Unit tests for space name validation (change task 3.1).

The tests use plain string arguments only; no filesystem access happens
here, so the real ~/workspace/spaces is never touched.
"""

import pytest

from space import space


@pytest.mark.parametrize("name", ["feature-auth", "my_space2", "A1", "a-b_c9"])
def test_valid_names_are_accepted(name):
    assert space.validate_space_name(name) is None


@pytest.mark.parametrize("name", ["my space", " leading", "trailing ", "my\tname"])
def test_names_with_whitespace_are_rejected(name):
    with pytest.raises(ValueError):
        space.validate_space_name(name)


@pytest.mark.parametrize("name", ["foo/bar", "foo\\bar"])
def test_names_with_path_separators_are_rejected(name):
    with pytest.raises(ValueError):
        space.validate_space_name(name)


def test_leading_hyphen_is_rejected():
    with pytest.raises(ValueError):
        space.validate_space_name("-bad")


def test_empty_name_is_rejected():
    with pytest.raises(ValueError):
        space.validate_space_name("")


def test_leading_underscore_is_rejected():
    with pytest.raises(ValueError):
        space.validate_space_name("_bad")


def test_error_message_is_one_line_and_names_the_pattern():
    with pytest.raises(ValueError) as excinfo:
        space.validate_space_name("my space")

    message = str(excinfo.value)
    assert message == f"invalid space name 'my space': must match {space.NAME_PATTERN}"
    assert "\n" not in message
"""Unit tests for spaces root resolution (change task 2.1).

All tests use throwaway string paths and monkeypatched environment
variables; resolution only computes a path and nothing is created on
disk, so the real ~/workspace/spaces is never touched.
"""

from pathlib import Path

import pytest

from space import paths


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Guarantee SPACES_ROOT is not inherited from the parent process."""
    monkeypatch.delenv(paths.ENV_VAR, raising=False)
    yield


def test_option_wins_over_env(monkeypatch, tmp_path):
    option_root = tmp_path / "option-root"
    env_root = tmp_path / "env-root"
    monkeypatch.setenv(paths.ENV_VAR, str(env_root))

    resolved = paths.resolve_spaces_root(str(option_root))

    assert resolved == option_root
    assert resolved != env_root


def test_option_expands_user(monkeypatch):
    monkeypatch.setenv(paths.ENV_VAR, "/tmp/should-not-win")

    resolved = paths.resolve_spaces_root("~/roots")

    assert resolved == Path.home() / "roots"


def test_env_fallback_when_no_option(monkeypatch, tmp_path):
    env_root = tmp_path / "env-root"
    monkeypatch.setenv(paths.ENV_VAR, str(env_root))

    resolved = paths.resolve_spaces_root(None)

    assert resolved == env_root


def test_empty_env_falls_through_to_default(monkeypatch):
    monkeypatch.setenv(paths.ENV_VAR, "")

    resolved = paths.resolve_spaces_root(None)

    assert resolved == Path.home() / "workspace" / "spaces"


def test_default_when_nothing_set(monkeypatch):
    monkeypatch.delenv(paths.ENV_VAR, raising=False)

    resolved = paths.resolve_spaces_root(None)

    assert resolved == Path.home() / "workspace" / "spaces"
    assert resolved.is_absolute()


def test_default_constant_matches_home(monkeypatch):
    monkeypatch.delenv(paths.ENV_VAR, raising=False)

    assert paths.DEFAULT_SPACES_ROOT == Path.home() / "workspace" / "spaces"
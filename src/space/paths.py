"""Spaces root resolution: --spaces-root option > $SPACES_ROOT > ~/workspace/spaces."""

import os
from pathlib import Path

#: Environment variable consulted when no --spaces-root option is given.
ENV_VAR = "SPACES_ROOT"

#: Default spaces root used when neither the option nor the env var is set.
DEFAULT_SPACES_ROOT = Path.home() / "workspace" / "spaces"


def resolve_spaces_root(value: str | None) -> Path:
    """Resolve the spaces root directory.

    Precedence (highest first):

    1. ``value`` -- the raw ``--spaces-root`` option (``None`` when not
       given), with ``~`` expanded when present.
    2. The ``SPACES_ROOT`` environment variable, when set and non-empty.
    3. The default ``~/workspace/spaces``.

    This only computes a path; nothing is created or touched on disk.
    """
    if value is not None:
        return Path(value).expanduser()

    env_value = os.environ.get(ENV_VAR)
    if env_value:
        return Path(env_value).expanduser()

    return DEFAULT_SPACES_ROOT
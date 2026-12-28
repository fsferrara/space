"""Space operations: name validation, space creation, and space.yaml handling.

The `list` operation is implemented in a later task (4.1).
"""

import re
from pathlib import Path

#: Allowed space names: the first character must be alphanumeric; subsequent
#: characters may also be hyphens and underscores. Whitespace and path
#: separators are rejected.
NAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]*$"

#: Name of the metadata file that marks a directory as a managed space.
METADATA_FILE = "space.yaml"

_NAME_RE = re.compile(NAME_PATTERN)


def validate_space_name(name: str) -> None:
    """Validate a space name, raising ``ValueError`` when it is invalid.

    A name is valid when it matches ``NAME_PATTERN``; any other name --
    including one containing whitespace, a path separator, a leading
    hyphen/underscore, or an empty string -- is rejected with a one-line
    error naming the allowed pattern.

    This only validates the string; nothing is created or touched on disk.
    """
    if not _NAME_RE.fullmatch(name):
        raise ValueError(f"invalid space name {name!r}: must match {NAME_PATTERN}")


def create_space(root: Path, name: str) -> Path:
    """Create the space directory ``<root>/<name>`` with its metadata file.

    The spaces root (including missing parents) is created when needed. The
    space directory is created only when nothing with that name exists under
    the root; when the target already exists this raises ``FileExistsError``
    without creating or touching anything.

    ``space.yaml`` is written with ``space: <name>`` as its first line and is
    never parsed back (the metadata schema is deliberately open).

    Returns the path of the created space directory.
    """
    validate_space_name(name)

    root.mkdir(parents=True, exist_ok=True)

    target = root / name
    if target.exists():
        raise FileExistsError(f"space {name!r} already exists: {target}")

    target.mkdir()
    (target / METADATA_FILE).write_text(f"space: {name}\n", encoding="utf-8")
    return target
"""Space name validation; create/list operations and space.yaml handling
are implemented in later tasks (3.2, 4.1).
"""

import re

#: Allowed space names: the first character must be alphanumeric; subsequent
#: characters may also be hyphens and underscores. Whitespace and path
#: separators are rejected.
NAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]*$"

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
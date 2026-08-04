"""Exceptions raised by opossum, all reported as clean CLI errors."""


class OpossumError(Exception):
    """Base class for expected, user-facing failures."""


class NotFoundError(OpossumError):
    """A section or entry the user referenced does not exist."""


class DuplicateError(OpossumError):
    """The requested addition already exists in the list."""

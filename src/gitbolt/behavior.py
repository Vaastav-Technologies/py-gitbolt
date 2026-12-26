#!/usr/bin/env python3
# coding=utf-8

"""
The switch between strict and lenient reading of broken data.

``GB_LENIENT`` is read once, when gitbolt is imported, into ``LENIENT``. It must be set before then: changing it later in
a running process changes nothing.

* **Strict** (the default): gitbolt refuses data that is malformed or that Python's types can't hold, even where git still
  reads it (such as a commit date without a UTC offset). Each refusal explains why.
* **Lenient**: gitbolt reads as much of such data as it can, and warns with ``GitLenientWarning``. An application can then
  still work with old or damaged history.

It covers the author and committer of a commit for now. The functions that read them take a ``lenient`` parameter whose
default is ``LENIENT``, so a caller (or a test) can choose per call.
"""
import os
import warnings

from vt.utils.errors.error_specs import ERR_INVALID_USAGE

from gitbolt.exceptions import GitboltError, GitLenientWarning

_PACKAGE_DIR: str = os.path.join(os.path.dirname(__file__), "")
"""
The directory of gitbolt's own code, with a trailing separator.
"""

LENIENT_ENV_VAR = "GB_LENIENT"
"""
The environment variable that turns lenient mode on.
"""

# TODO: move _ON_VALUES and _OFF_VALUES to vt-commons, as other projects can use them too.
_ON_VALUES = frozenset({"1", "true", "yes", "on"})
"""
Values that turn lenient mode on, compared case-insensitively.
"""

_OFF_VALUES = frozenset({"", "0", "false", "no", "off"})
"""
Values that leave lenient mode off, compared case-insensitively.
"""


def parse_lenient(value: str | None) -> bool:
    """
    Tell whether a value of ``GB_LENIENT`` turns lenient mode on.

    Examples:

      * ``None`` (the variable isn't set) leaves it off:

        >>> parse_lenient(None)
        False

      * ``1``, ``true``, ``yes`` and ``on`` turn it on, in any case:

        >>> [parse_lenient(_value) for _value in ("1", "true", "Yes", "ON")]
        [True, True, True, True]

      * An empty value, ``0``, ``false``, ``no`` and ``off`` leave it off, in any case:

        >>> [parse_lenient(_value) for _value in ("", "0", "False", "no", "OFF")]
        [False, False, False, False, False]

      * Any other value is refused, so that a typo can't leave it off unnoticed:

        >>> parse_lenient("maybe")
        Traceback (most recent call last):
        gitbolt.exceptions.GitboltError: ValueError: Invalid GB_LENIENT value: 'maybe'. Use 1, true, yes or on to turn lenient mode on, or 0, false, no, off or an empty value to leave it off.

    :param value: the variable's value, or ``None`` when it isn't set.
    :returns: ``True`` when the value turns lenient mode on.
    :raises GitboltError: with the ``ERR_INVALID_USAGE`` exit code, when the value is neither an on nor an off value.
    """
    normalized = "" if value is None else value.strip().lower()
    if normalized in _ON_VALUES:
        return True
    if normalized in _OFF_VALUES:
        return False
    raise GitboltError(f"Invalid {LENIENT_ENV_VAR} value: {value!r}. Use 1, true, yes or on to turn lenient "
                       f"mode on, or 0, false, no, off or an empty value to leave it off.",
                       exit_code=ERR_INVALID_USAGE) from ValueError(value)


LENIENT: bool = parse_lenient(os.environ.get(LENIENT_ENV_VAR))
"""
Whether gitbolt reads broken data instead of refusing it, read from ``GB_LENIENT`` once, when gitbolt is imported.
Importing gitbolt raises ``GitboltError`` (``ERR_INVALID_USAGE``) when the variable has an invalid value.
"""


def warn_lenient(message: str) -> None:
    """
    Warn that data was read which gitbolt refuses in strict mode.

    The warning points at the caller's code, as gitbolt's own code is skipped. Python shows a repeated warning only once
    for the same text and place, so ``message`` must name the object it is about.

    Examples:

      * The warning is a ``GitLenientWarning`` with the given message:

        >>> with warnings.catch_warnings(record=True) as _caught:
        ...     warnings.simplefilter("always")
        ...     warn_lenient("Read the date of commit abc as 1970-01-01.")
        >>> _caught[0].category.__name__, str(_caught[0].message)
        ('GitLenientWarning', 'Read the date of commit abc as 1970-01-01.')

    :param message: what was wrong, where, and how it was read.
    """
    warnings.warn(message, GitLenientWarning, skip_file_prefixes=(_PACKAGE_DIR,))

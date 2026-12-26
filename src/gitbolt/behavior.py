#!/usr/bin/env python3
# coding=utf-8

"""
Switches for how closely gitbolt follows git's own behavior.

``GB_EXACT_GIT_UNSAFE_BEHAVE`` is read once, when gitbolt is imported, into ``EXACT_GIT_BEHAVIOR``. It must be set
before then: changing it later in a running process changes nothing.

By default, gitbolt refuses data that git's fsck refuses, even where git's other commands still read it (such as a
commit date without a UTC offset), and each refusal explains why. With exact git behavior on, gitbolt reads such data
as git does, or as closely as Python's types allow, and warns with ``GitExactBehaviorWarning`` instead. It is meant as an
escape hatch, so that an application can still work with old or damaged history.

Every function that can refuse takes an ``exact_git_behavior`` parameter whose default is ``EXACT_GIT_BEHAVIOR``, so
a caller (or a test) can choose per call.
"""
import os

from vt.utils.errors.error_specs import ERR_INVALID_USAGE

from gitbolt.exceptions import GitboltError

EXACT_GIT_BEHAVIOR_ENV_VAR = "GB_EXACT_GIT_UNSAFE_BEHAVE"
"""
The environment variable that turns exact git behavior on.
"""

# TODO: move _ON_VALUES and _OFF_VALUES to vt-commons, as other projects can use them too.
_ON_VALUES = frozenset({"1", "true", "yes", "on"})
"""
Values that turn exact git behavior on, compared case-insensitively.
"""

_OFF_VALUES = frozenset({"", "0", "false", "no", "off"})
"""
Values that leave exact git behavior off, compared case-insensitively.
"""


def parse_exact_git_behavior(value: str | None) -> bool:
    """
    Tell whether a value of ``GB_EXACT_GIT_UNSAFE_BEHAVE`` turns exact git behavior on.

    Examples:

      * ``None`` (the variable isn't set) leaves it off:

        >>> parse_exact_git_behavior(None)
        False

      * ``1``, ``true``, ``yes`` and ``on`` turn it on, in any case:

        >>> [parse_exact_git_behavior(_value) for _value in ("1", "true", "Yes", "ON")]
        [True, True, True, True]

      * An empty value, ``0``, ``false``, ``no`` and ``off`` leave it off, in any case:

        >>> [parse_exact_git_behavior(_value) for _value in ("", "0", "False", "no", "OFF")]
        [False, False, False, False, False]

      * Any other value is refused, so that a typo can't leave it off unnoticed:

        >>> parse_exact_git_behavior("maybe")
        Traceback (most recent call last):
        gitbolt.exceptions.GitboltError: ValueError: Invalid GB_EXACT_GIT_UNSAFE_BEHAVE value: 'maybe'. Use 1, true, yes or on to turn exact git behavior on, or 0, false, no, off or an empty value to leave it off.

    :param value: the variable's value, or ``None`` when it isn't set.
    :returns: ``True`` when the value turns exact git behavior on.
    :raises GitboltError: with the ``ERR_INVALID_USAGE`` exit code, when the value is neither an on nor an off value.
    """
    normalized = "" if value is None else value.strip().lower()
    if normalized in _ON_VALUES:
        return True
    if normalized in _OFF_VALUES:
        return False
    raise GitboltError(f"Invalid {EXACT_GIT_BEHAVIOR_ENV_VAR} value: {value!r}. Use 1, true, yes or on to turn exact "
                       f"git behavior on, or 0, false, no, off or an empty value to leave it off.",
                       exit_code=ERR_INVALID_USAGE) from ValueError(value)


EXACT_GIT_BEHAVIOR: bool = parse_exact_git_behavior(os.environ.get(EXACT_GIT_BEHAVIOR_ENV_VAR))
"""
Whether gitbolt behaves exactly as git does, read from ``GB_EXACT_GIT_UNSAFE_BEHAVE`` once, when gitbolt is imported.
Importing gitbolt raises ``GitboltError`` (``ERR_INVALID_USAGE``) when the variable has an invalid value.
"""

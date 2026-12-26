#!/usr/bin/env python3
# coding=utf-8

"""
Exceptions specific to git.
"""

from vt.utils.errors.error_specs.exceptions import VTException, VTExitingException


class GitException(VTException):
    """
    ``VTException`` specific to git.

    Examples:

      * raise exception:

        >>> raise GitException()
        Traceback (most recent call last):
        gitbolt.exceptions.GitException

      * raise exception with a message:

        >>> raise GitException('unexpected.')
        Traceback (most recent call last):
        gitbolt.exceptions.GitException: unexpected.

      * raise exception from another exception:

        >>> raise GitException() from ValueError
        Traceback (most recent call last):
        gitbolt.exceptions.GitException: ValueError

    ... rest examples mimic ``VTException`` examples.
    """

    pass


class GitExitingException(GitException, VTExitingException):
    """
    ``GitException`` that carries an ``exit_code``.
    """

    pass


class GitboltError(VTExitingException):
    """
    Raised when gitbolt itself is misused or misconfigured, as opposed to git failing.

    It carries an ``exit_code`` so that an application can catch it and exit cleanly with that code, without a stack
    trace.

    An invalid environment variable raises it while gitbolt is being imported, when this class can't be imported either.
    Catch its base class ``VTExitingException`` around the import for that.

    Examples:

      * raise it with a message and an exit code, from the error that caused it:

        >>> raise GitboltError('bad config.', exit_code=64) from ValueError('x')
        Traceback (most recent call last):
        gitbolt.exceptions.GitboltError: ValueError: bad config.
    """

    pass


class GitExactBehaviorWarning(UserWarning):
    """
    Warned when gitbolt reads data that it would refuse, because exact git behavior is on.

    Exact git behavior (``GB_EXACT_GIT_UNSAFE_BEHAVE``) makes gitbolt read malformed data instead of refusing it. The
    warning says what was wrong and how it was read, so the application knows it is working on such data.
    """

    pass

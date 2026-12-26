#!/usr/bin/env python3
# coding=utf-8

"""
Exceptions specific to git.
"""

from typing import Any, Final

from vt.utils.errors.error_specs import ERR_INVALID_USAGE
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


class GitLenientWarning(UserWarning):
    """
    Warned when gitbolt reads data that it would refuse, because lenient mode is on.

    Lenient mode (``GB_LENIENT``) makes gitbolt read broken data instead of refusing it. The warning says what was wrong
    and how it was read, so the application knows it is working on such data.
    """

    pass


GIT_UNREADABLE_PROPS_MSG: Final[str] = "Can't read {value!r} back into props: {reason}."
"""
The message of ``GitUnreadablePropsException``, from the offending value and the reason.
"""


class GitUnreadablePropsException(GitExitingException):
    """
    Raised when what a ``Git`` was given can't be read back into its props, like a main option given as text that
    gitbolt's models can't hold.

    Examples:

      * The message names the value and the reason:

        >>> raise GitUnreadablePropsException("--shallow-file", "GitOpts has no field for it")
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read '--shallow-file' back into props: GitOpts has no field for it.

      * Both are kept, and the exit code is for an invalid usage by default:

        >>> _e = GitUnreadablePropsException("--shallow-file", "GitOpts has no field for it")
        >>> _e.value, _e.reason, _e.exit_code
        ('--shallow-file', 'GitOpts has no field for it', 2)
    """

    def __init__(
        self,
        value: str,
        reason: str,
        *args: Any,
        exit_code: int = ERR_INVALID_USAGE,
        **kwargs: Any,
    ) -> None:
        """
        Make the exception for a value that can't be read back.

        :param value: the offending value, as the ``Git`` was given it.
        :param reason: why it can't be read back, without a final full stop.
        :param args: more arguments for ``GitExitingException``.
        :param exit_code: the exit code for a program that exits on this exception.
        :param kwargs: more keyword arguments for ``GitExitingException``.
        """
        super().__init__(
            GIT_UNREADABLE_PROPS_MSG.format(value=value, reason=reason),
            *args,
            exit_code=exit_code,
            **kwargs,
        )
        self.value = value
        self.reason = reason

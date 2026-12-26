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

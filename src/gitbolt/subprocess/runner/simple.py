#!/usr/bin/env python3
# coding=utf-8

"""
A simple and straight-forward git command subprocess runner implementation.
"""

from __future__ import annotations

import pathlib
import subprocess
from subprocess import CompletedProcess, Popen
from typing import overload, override, Any, Literal

from gitbolt.subprocess.constants import GIT_CMD
from gitbolt.subprocess.exceptions import GitCmdException
from gitbolt.subprocess.runner import GitCommandRunner


def _message_args(stderr: str | bytes | None) -> tuple[str, ...]:
    """
    Get the message arguments of a ``GitCmdException`` from git's stderr.

    Examples:

      * Text is the message as it is:

        >>> _message_args("fatal: bad revision")
        ('fatal: bad revision',)

      * Bytes are decoded:

        >>> _message_args(b"fatal: bad revision")
        ('fatal: bad revision',)

      * Bytes that aren't UTF-8 are escaped, so that an error is never hidden by a decoding error:

        >>> _message_args(b"fatal: \\xff")
        ('fatal: \\\\xff',)

      * There is no message when stderr was not captured, or is empty. The exception then uses its default one:

        >>> _message_args(None)
        ()
        >>> _message_args(b"")
        ()

    :param stderr: stderr of the failed command. ``None`` if it was not captured.
    :return: the message as the only item, or an empty tuple for the default message.
    """
    if not stderr:
        return ()
    if isinstance(stderr, bytes):
        return (stderr.decode("utf-8", errors="backslashreplace"),)
    return (stderr,)


class SimpleGitCR(GitCommandRunner):
    """
    Simple git command runner that simply runs everything `as-is` in a subprocess.
    """

    def __init__(self, git_prog: str | pathlib.Path = GIT_CMD):
        """
        :param git_prog: git program name/location. Useful when user wants to run a separate git version/git emulator.
        """
        self._git_prog = git_prog

    @overload
    @override
    def run_git_command(
        self,
        main_cmd_args: list[str],
        subcommand_args: list[str],
        *subprocess_run_args: Any,
        _input: str,
        text: Literal[True],
        **subprocess_run_kwargs: Any,
    ) -> CompletedProcess[str]: ...

    @overload
    @override
    def run_git_command(
        self,
        main_cmd_args: list[str],
        subcommand_args: list[str],
        *subprocess_run_args: Any,
        _input: bytes,
        text: Literal[False],
        **subprocess_run_kwargs: Any,
    ) -> CompletedProcess[bytes]: ...

    @overload
    @override
    def run_git_command(
        self,
        main_cmd_args: list[str],
        subcommand_args: list[str],
        *subprocess_run_args: Any,
        text: Literal[True],
        **subprocess_run_kwargs: Any,
    ) -> CompletedProcess[str]: ...

    @overload
    @override
    def run_git_command(
        self,
        main_cmd_args: list[str],
        subcommand_args: list[str],
        *subprocess_run_args: Any,
        text: Literal[False] = ...,
        **subprocess_run_kwargs: Any,
    ) -> CompletedProcess[bytes]: ...

    @override
    def run_git_command(
        self,
        main_cmd_args: list[str],
        subcommand_args: list[str],
        *subprocess_run_args: Any,
        _input: str | bytes | None = None,
        text: Literal[True, False] = False,
        **subprocess_run_kwargs: Any,
    ) -> CompletedProcess[str] | CompletedProcess[bytes]:
        try:
            return subprocess.run(
                self.make_cmd(main_cmd_args, subcommand_args),
                *subprocess_run_args,
                input=_input,
                text=text,
                **subprocess_run_kwargs,
            )
        except subprocess.CalledProcessError as e:
            raise GitCmdException(
                *_message_args(e.stderr), called_process_error=e, exit_code=e.returncode
            ) from e

    @overload
    @override
    def popen_git_command(
        self,
        main_cmd_args: list[str],
        subcommand_args: list[str],
        *popen_run_args: Any,
        text: Literal[False],
        **popen_run_kwargs: Any,
    ) -> Popen[bytes]: ...

    @overload
    @override
    def popen_git_command(
        self,
        main_cmd_args: list[str],
        subcommand_args: list[str],
        *popen_run_args: Any,
        text: Literal[True],
        **popen_run_kwargs: Any,
    ) -> Popen[str]: ...

    @override
    def popen_git_command(
        self,
        main_cmd_args: list[str],
        subcommand_args: list[str],
        *popen_run_args: Any,
        text: Literal[True, False],
        **popen_run_kwargs: Any,
    ) -> Popen[str] | Popen[bytes]:
        try:
            return subprocess.Popen(
                self.make_cmd(main_cmd_args, subcommand_args),
                *popen_run_args,
                text=text,
                **popen_run_kwargs,
            )
        except subprocess.CalledProcessError as e:
            raise GitCmdException(
                e.stderr, called_process_error=e, exit_code=e.returncode
            ) from e

    @override
    def make_cmd(self, main_cmd_args: list[str], sub_cmd_args: list[str]) -> list[str]:
        return [str(self.git_prog), *main_cmd_args, *sub_cmd_args]

    @override
    @property
    def git_prog(self) -> str | pathlib.Path:
        return self._git_prog

#!/usr/bin/env python3
# coding=utf-8

"""
Helper interfaces for ``git worktree`` subcommand with default implementation for subprocess calls.
"""
import abc
from datetime import datetime
from pathlib import Path
from typing import Literal, Iterable

from vt.utils.commons.commons.core_py import (
    Unset,
    UNSET,  # noqa: F401 - not used by the code, but the module doctests use it
    is_unset,
)

from gitbolt.subprocess.constants import (
    WORKTREE_CMD,
    WORKTREE_LIST_CMD,
    WORKTREE_ADD_CMD,
    WORKTREE_MOVE_CMD,
    WORKTREE_REMOVE_CMD,
    WORKTREE_REPAIR_CMD,
    WORKTREE_LOCK_CMD,
    WORKTREE_UNLOCK_CMD,
    WORKTREE_PRUNE_CMD,
)


# TODO(#125): move build_non_none_list() to vt-commons, next to its UNSET helpers (is_unset(), not_none_not_unset()),
#  and import it from there. Keep its behaviour and doctests as they are.
def build_non_none_list(*vals: str | Unset | Iterable[str] | None) -> list[str]:
    """
    Build a list of strings from supplied params ``vals``.

    Examples:

    >>> assert len(build_non_none_list()) == 0

    >>> assert len(build_non_none_list(UNSET)) == 0

    >>> assert len(build_non_none_list(UNSET, UNSET)) == 0

    >>> assert build_non_none_list(UNSET, ["-b", "-c"]) == ["-b", "-c"]

    >>> assert build_non_none_list(UNSET, ["-b", "-c"], UNSET) == ["-b", "-c"]

    >>> assert build_non_none_list(UNSET, ["-b", "-c"], UNSET, "--detach", "--my-opt") == ["-b", "-c", "--detach", "--my-opt"]

    >>> assert build_non_none_list([]) == []

    :param vals: values to include in the options building list.
    :returns: list of strings representing cli options.
    """
    ret_list: list[str] = []
    for val in vals:
        if val is not None:
            if not isinstance(val, Unset):
                if not isinstance(val, str) and isinstance(val, Iterable):
                    ret_list.extend(val)
                else:
                    ret_list.append(val)
    return ret_list


def format_expiry_date(date: datetime) -> str:
    """
    Write a datetime so that git reads exactly that time from it: as the seconds since 1970.

    Git guesses what other forms mean. It reads ``05/03/2026`` as 3 May, and an ISO 8601 date before 1970 or from 2100
    on as a wholly different one, without an error.

    Examples:

      * The time is the same in every timezone:

        >>> from datetime import timedelta, timezone
        >>> format_expiry_date(datetime(2026, 3, 5, 10, tzinfo=timezone.utc))
        '@1772704800 +0000'
        >>> format_expiry_date(datetime(2026, 3, 5, 15, 30, tzinfo=timezone(timedelta(hours=5, minutes=30))))
        '@1772704800 +0000'

      * A datetime without a timezone is in local time:

        >>> _naive = datetime(2026, 3, 5, 10)
        >>> assert format_expiry_date(_naive) == format_expiry_date(_naive.astimezone())

      * A time before 1970 is refused, as git has no way to hold it:

        >>> format_expiry_date(datetime(1969, 12, 31, tzinfo=timezone.utc))
        Traceback (most recent call last):
        ValueError: 1969-12-31 00:00:00+00:00 is out of range for an expiry date.

    :param date: the time to write. Fractions of a second are dropped, as git counts in whole seconds.
    :returns: the time in the form ``@<seconds since 1970> +0000``.
    :raises ValueError: when ``date`` is before 1970, or has no timezone and is too early or too late for the system to
        convert from local time.
    """
    message = f"{date} is out of range for an expiry date."
    try:
        seconds = int(date.replace(microsecond=0).timestamp())
    except (OSError, OverflowError, ValueError) as e:  # the range of local times depends on the system
        raise ValueError(message) from e
    if seconds < 0:
        raise ValueError(message)
    return f"@{seconds} +0000"


def handle_bool_opt(arg: bool | Unset, opt_str: str) -> str | Unset:
    """
    Examples:

    >>> assert handle_bool_opt(UNSET, "") == UNSET

    >>> assert handle_bool_opt(True, "my-opt") == "--my-opt"

    >>> assert handle_bool_opt(False, "my-opt") == "--no-my-opt"

    >>> handle_bool_opt("garbage", "my-opt") # type: ignore[arg-type]
    Traceback (most recent call last):
    ValueError: my-opt must either be a bool or remain Unset.

    """
    if arg is True:
        return f"--{opt_str}"
    elif arg is False:
        return f"--no-{opt_str}"
    elif is_unset(arg):
        return arg
    else:
        raise ValueError(f"{opt_str} must either be a bool or remain Unset.")


def handle_true_opt(arg: Literal[True] | Unset, opt_str: str, single_dash: bool = False) -> str | Unset:
    """
    Examples:

    >>> assert handle_true_opt(UNSET, "") == UNSET

    >>> assert handle_true_opt(UNSET, "my-opt") == UNSET

    >>> assert handle_true_opt(True, "my-opt") == "--my-opt"

    >>> assert handle_true_opt(True, "a", True) == "-a"

    >>> assert handle_true_opt(UNSET, "a", True) == UNSET

    >>> handle_true_opt(False, "my-opt") # type: ignore[arg-type]
    Traceback (most recent call last):
    ValueError: my-opt must either be true or remain Unset.

    >>> handle_true_opt("garbage", "my-opt") # type: ignore[arg-type]
    Traceback (most recent call last):
    ValueError: my-opt must either be true or remain Unset.

    """
    if arg is True:
        if single_dash:
            return f"-{opt_str}"
        return f"--{opt_str}"
    elif isinstance(arg, Unset):
        return arg
    else:
        raise ValueError(f"{opt_str} must either be true or remain Unset.")


def handle_str_bool_opt(arg: bool | Unset | str, opt_str: str) -> list[str] | Unset:
    if arg is False:
        return [f"--no-{opt_str}"]
    elif is_unset(arg):
        return arg
    elif isinstance(arg, str):
        return [f"--{opt_str}", arg]
    else:
        raise ValueError(f"{opt_str} must either have a value, be False or remain Unset.")


class WorktreeCLIArgsBuilder(abc.ABC):
    def build_list_cli_args(self, *, verbose: bool | Unset, porcelain: Literal[True, False] | Unset,
                            z: Literal[True] | Unset) -> list[str]:
        return [WORKTREE_CMD, WORKTREE_LIST_CMD,
                *build_non_none_list(self._handle_verbose_option(verbose),
                                     self._handle_porcelain_option(porcelain),
                                     self._handle_z_option(z))]

    def build_lock_cli_args(self, worktree: Path, reason: str | Literal[False] | Unset) -> list[str]:
         return [WORKTREE_CMD, WORKTREE_LOCK_CMD, str(worktree),
                 *build_non_none_list(self._handle_reason_option(reason))]

    def build_unlock_cli_args(self, worktree) -> list[str]:
        return [WORKTREE_CMD, WORKTREE_UNLOCK_CMD, str(worktree)]

    def build_move_cli_args(self, worktree: Path, new_path: Path, *, force: bool | Unset,
                            reforce: bool | Unset, relative_paths: bool | Unset) -> list[str]:
        return [WORKTREE_CMD, WORKTREE_MOVE_CMD, str(worktree), str(new_path),
                *build_non_none_list(
                    self._handle_force_option(force),
                    self._handle_reforce_option(reforce),
                    self._handle_relative_paths_option(relative_paths),
        )]

    def build_prune_cli_args(self, dry_run: bool | Unset, verbose: bool | Unset,
                             expire: Literal[False] | int | datetime | Unset) -> list[str]:
        return [WORKTREE_CMD, WORKTREE_PRUNE_CMD,
                *build_non_none_list(
                    self._handle_dry_run(dry_run),
                    self._handle_verbose_option(verbose),
                    self._handle_expire_option(expire))]

    def build_remove_cli_args(self, worktree: Path, *, force: bool | Unset, reforce: bool | Unset) -> list[str]:
        return [WORKTREE_CMD, WORKTREE_REMOVE_CMD, str(worktree),
                *build_non_none_list(
                    self._handle_force_option(force),
                    self._handle_reforce_option(reforce)
                )]

    def build_repair_cli_args(self, *worktrees: Path, relative_paths: bool | Unset) -> list[str]:
        return [WORKTREE_CMD, WORKTREE_REPAIR_CMD, *[str(worktree) for worktree in worktrees],
                *build_non_none_list(
                    self._handle_relative_paths_option(relative_paths)
                )]

    def build_add_cli_args(self, worktree: Path, commit_ish: str | None, *, force: bool | Unset,
                reforce: bool | Unset, new_branch: str | Unset, new_branch_force: str | Unset,
                orphan: Literal[True] | Unset, detach: Literal[True] | Unset,
                checkout: bool | Unset, lock: bool | Unset,
                reason: str | Literal[False] | Unset, quiet: bool | Unset,
                track: bool | Unset, guess_remote: bool | Unset,
                relative_paths: bool | Unset) -> list[str]:
        # git worktree add [<options>] <path> [<commit-ish>]: options first, then the positionals.
        cmd_list = [WORKTREE_CMD, WORKTREE_ADD_CMD, ]
        cmd_list.extend(
                build_non_none_list(
                    self._handle_force_option(force),
                    self._handle_reforce_option(reforce),
                    self._handle_new_branch_option(new_branch),
                    self._handle_new_branch_force_option(new_branch_force),
                    self._handle_orphan_option(orphan),
                    self._handle_detach_option(detach),
                    self._handle_checkout_option(checkout),
                    self._handle_lock_option(lock),
                    self._handle_reason_option(reason),
                    self._handle_quiet_option(quiet),
                    self._handle_track_option(track),
                    self._handle_guess_remote_option(guess_remote),
                    self._handle_relative_paths_option(relative_paths),
                ))
        cmd_list.append(str(worktree))
        if commit_ish is not None:
            cmd_list.append(commit_ish)
        return cmd_list

    def _handle_verbose_option(self, verbose: bool | Unset) -> str | Unset:
        return handle_bool_opt(verbose, "verbose")

    def _handle_porcelain_option(self, porcelain: Literal[True, False] | Unset) -> str | Unset:
        return handle_bool_opt(porcelain, "porcelain")

    def _handle_z_option(self, z: Literal[True] | Unset) -> str | Unset:
        return handle_true_opt(z, "z", True)

    def _handle_reason_option(self, reason: str | Literal[False] | Unset) -> list[str] | Unset:
        return handle_str_bool_opt(reason, "reason")

    def _handle_force_option(self, force: bool | Unset) -> str | Unset:
        return handle_bool_opt(force, "force")

    def _handle_reforce_option(self, reforce: bool | Unset) -> str | Unset:
        return self._handle_force_option(reforce)

    def _handle_relative_paths_option(self, relative_paths: bool | Unset) -> str | Unset:
        return handle_bool_opt(relative_paths, "relative-paths")

    def _handle_dry_run(self, dry_run: bool | Unset) -> str | Unset:
        return handle_bool_opt(dry_run, "dry-run")

    def _handle_expire_option(self, expire: Literal[False] | int | datetime | Unset) -> list[str] | Unset:
        if is_unset(expire):
            return UNSET
        expire_str = "expire"
        if expire is False:
            return [f"--no-{expire_str}"]
        elif isinstance(expire, datetime):
            return [f"--{expire_str}", format_expiry_date(expire)]
        elif isinstance(expire, int):
            return [f"--{expire_str}", str(expire)]
        else:
            raise ValueError(f"{expire} must either have a datetime value, int value, be False or remain Unset.")

    def _handle_new_branch_option(self, new_branch: str | Unset) -> list[str] | Unset:
        return self._new_branch_option_helper(new_branch, "-b")

    def _handle_new_branch_force_option(self, new_branch_force: str | Unset) -> list[str] | Unset:
        return self._new_branch_option_helper(new_branch_force, "-B")

    def _handle_orphan_option(self, orphan: Literal[True] | Unset) -> str | Unset:
        return handle_true_opt(orphan, "orphan")

    def _handle_detach_option(self, detach: Literal[True] | Unset) -> str | Unset:
        return handle_true_opt(detach, "detach")

    def _handle_checkout_option(self, checkout: bool | Unset) -> str | Unset:
        return handle_bool_opt(checkout, "checkout")

    def _handle_lock_option(self, lock: bool | Unset) -> str | Unset:
        return handle_bool_opt(lock, "lock")

    def _handle_quiet_option(self, quiet: bool | Unset) -> str | Unset:
        return handle_bool_opt(quiet, "quiet")

    def _handle_track_option(self, track: bool | Unset) -> str | Unset:
        return handle_bool_opt(track, "track")

    def _handle_guess_remote_option(self, guess_remote: bool | Unset) -> str | Unset:
        return handle_bool_opt(guess_remote, "guess-remote")

    def _new_branch_option_helper(self, new_branch: str | Unset, opt_str: str) -> list[str] | Unset:
        if is_unset(new_branch):
            return new_branch
        elif isinstance(new_branch, str):
            # The branch name is the option's value; commit-ish is a positional placed after <path>.
            return [opt_str, new_branch]
        else:
            raise ValueError(f"{opt_str} must either have a branch-name value or remain Unset.")

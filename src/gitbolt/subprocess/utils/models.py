#!/usr/bin/env python3
# coding=utf-8

"""
Models useful for session utilities.
"""
import dataclasses
import datetime
import re

from vt.utils.errors.error_specs import ERR_DATA_FORMAT_ERR

from gitbolt.exceptions import GitExitingException

_GIT_DATE_PATTERN: re.Pattern[bytes] = re.compile(rb"(?P<seconds>\d+) (?P<sign>[+-])(?P<offset>\d+)")
"""
The date of an author/committer line in a commit object: Unix seconds, a space, then the offset from UTC as:

``+HHMM`` or ``-HHMM``

git reads the offset as a number, so it may have fewer or more digits: ``+530`` is ``+0530``.
"""

_EPOCH: datetime.datetime = datetime.datetime(1970, 1, 1, tzinfo=datetime.UTC)
"""
The instant that Unix seconds count from.
"""


@dataclasses.dataclass
class GitRawActor:
    """
    The author or committer of a commit, as stored in the commit object.
    """

    name: bytes
    """
    The stored name.
    """

    email: bytes
    """
    The stored email, without its enclosing ``<`` and ``>``.
    """

    time: datetime.datetime
    """
    The stored instant in the stored offset, as an aware ``datetime``: its ``timestamp()`` is the stored Unix time and
    its ``utcoffset()`` is the stored offset, on every machine whatever its time zone.
    """

    @classmethod
    def from_commit_bytes(cls, commit_bytes: bytes, email_start_pattern: bytes = b" <",
                          email_end_pattern: bytes = b"> ") -> "GitRawActor":
        """
        Parse the author/committer value of a commit object into its name, email and time.

        The value is what follows ``author`` or ``committer`` and a space on its commit object line:
        ``<name> <<email>> <unix-seconds> <+|-HHMM>``. The time keeps both the stored instant and the stored offset
        from UTC, so it reads the same on every machine, whatever its time zone.

        A ``-0000`` offset reads as ``+0000``, as ``datetime`` can't tell the two apart.

        Examples:

          * The time is the stored instant, in the stored offset:

            >>> _actor = GitRawActor.from_commit_bytes(b"Suhas Srivastava <sss@vaastav.tech> 1700001000 +0530")
            >>> _actor.name
            b'Suhas Srivastava'
            >>> _actor.email
            b'sss@vaastav.tech'
            >>> _actor.time.timestamp()
            1700001000.0
            >>> _actor.time.isoformat()
            '2023-11-15T04:00:00+05:30'

          * A UTC time stays in UTC, whatever the machine's time zone:

            >>> GitRawActor.from_commit_bytes(b"Ann Author <ann@example.com> 1700001000 +0000").time.isoformat()
            '2023-11-14T22:30:00+00:00'

          * A negative offset is west of UTC:

            >>> GitRawActor.from_commit_bytes(b"Ann Author <ann@example.com> 1700001000 -0700").time.isoformat()
            '2023-11-14T15:30:00-07:00'

          * A date without an offset is refused, as git treats it as a bad date:

            >>> GitRawActor.from_commit_bytes(b"Suhas <sss@ss.ss> 1780211249")
            Traceback (most recent call last):
            gitbolt.exceptions.GitExitingException: ValueError: Malformed author/committer date: b'1780211249'

        :param commit_bytes: author/committer value of a commit object.
        :param email_start_pattern: bytes that separate the name from the email. Marks the email's beginning.
        :param email_end_pattern: bytes that separate the email from the date. Marks the email's ending.
        :returns: the parsed name, email and time.
        :raises GitExitingException: with the ``ERR_DATA_FORMAT_ERR`` exit code, when the date isn't
            ``<unix-seconds> <+|-HHMM>``, or when its instant or offset is out of the range ``datetime`` can hold.
        """
        email_pattern_start_index = commit_bytes.find(email_start_pattern)
        email_pattern_end_index = commit_bytes.rfind(email_end_pattern)
        email_start_index = email_pattern_start_index+len(email_start_pattern)
        email_end_index = email_pattern_end_index
        name = commit_bytes[:email_pattern_start_index]
        email = commit_bytes[email_start_index:email_end_index]
        time_bytes = commit_bytes[email_end_index+len(email_end_pattern):]
        return GitRawActor(name, email, _parse_git_date(time_bytes))


def _parse_git_date(time_bytes: bytes) -> datetime.datetime:
    """
    Get the instant and offset of a commit object's author/committer date: ``<unix-seconds> <+|-HHMM>``.

    The Unix seconds give the instant and the offset gives the time zone, so the result doesn't depend on the
    machine's time zone. The offset is read as git reads it: as a number whose last two digits are the minutes. They add
    to the hours (``+0575`` is 6 hours 15 minutes).

    Examples:

      * The instant stays the same and the offset is the stored one:

        >>> _1_parse_git_date = _parse_git_date(b"1700001000 +0530")
        >>> _1_parse_git_date.timestamp(), _1_parse_git_date.utcoffset()
        (1700001000.0, datetime.timedelta(seconds=19800))

      * ``-0000`` reads as UTC:

        >>> _parse_git_date(b"1700001000 -0000").utcoffset()
        datetime.timedelta(0)

      * ``+0000`` reads as UTC:

        >>> _parse_git_date(b"1700001000 +0000").utcoffset()
        datetime.timedelta(0)

      * An offset with fewer digits is read as git reads it:

        >>> _parse_git_date(b"1700001000 +530").utcoffset()
        datetime.timedelta(seconds=19800)

      * An offset without its sign is refused:

        >>> _parse_git_date(b"1700001000 0530")
        Traceback (most recent call last):
        gitbolt.exceptions.GitExitingException: ValueError: Malformed author/committer date: b'1700001000 0530'

      * An offset of a day or more is refused, as ``datetime`` can't hold it:

        >>> _parse_git_date(b"1700001000 +2400")
        Traceback (most recent call last):
        gitbolt.exceptions.GitExitingException: ValueError: Out of range author/committer date: b'1700001000 +2400'

    :param time_bytes: the date, as stored after the email on an author/committer line.
    :returns: an aware ``datetime`` of the stored instant in the stored offset.
    :raises GitExitingException: with the ``ERR_DATA_FORMAT_ERR`` exit code, when ``time_bytes`` isn't
        ``<unix-seconds> <+|-HHMM>``, or when its instant or offset is out of the range ``datetime`` can hold.
    """
    date_match = _GIT_DATE_PATTERN.fullmatch(time_bytes)
    if date_match is None:
        raise GitExitingException(f"Malformed author/committer date: {time_bytes!r}",
                                  exit_code=ERR_DATA_FORMAT_ERR) from ValueError(time_bytes)
    sign = -1 if date_match["sign"] == b"-" else 1
    hours, minutes = divmod(int(date_match["offset"]), 100)
    try:
        offset = sign * datetime.timedelta(hours=hours, minutes=minutes)
        # Not fromtimestamp(), as its range depends on the platform: Windows refuses years after 3000.
        instant = _EPOCH + datetime.timedelta(seconds=int(date_match["seconds"]))
        return instant.astimezone(datetime.timezone(offset))
    except (ValueError, OverflowError) as e:
        # ValueError: an offset of a day or more. OverflowError: a number or an instant too large for datetime.
        raise GitExitingException(f"Out of range author/committer date: {time_bytes!r}",
                                  exit_code=ERR_DATA_FORMAT_ERR) from e


@dataclasses.dataclass
class GitRawSignature:
    signature: bytes


@dataclasses.dataclass
class GPGGitRawSignature(GitRawSignature):
    pass


@dataclasses.dataclass
class SSHGitRawSignature(GitRawSignature):
    pass


@dataclasses.dataclass
class RawCommitBytesObj:
    """
    Commit info all in bytes as read from ``git cat-file --batch``.
    """
    commit_hash: bytes
    tree_hash: bytes
    parents: list[bytes]
    author: GitRawActor
    committer: GitRawActor
    signature: GitRawSignature | None
    message: bytes


@dataclasses.dataclass
class RawBytesValsOfCommit:
    tree_val: bytes
    commit_parents_vals: list[bytes]
    author_val: bytes
    committer_val: bytes
    signature_val: bytes | None
    commit_message: bytes

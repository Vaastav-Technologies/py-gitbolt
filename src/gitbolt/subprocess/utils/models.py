#!/usr/bin/env python3
# coding=utf-8

"""
Models useful for session utilities.
"""
import dataclasses
import datetime
import re

from vt.utils.errors.error_specs import ERR_DATA_FORMAT_ERR

from gitbolt.behavior import EXACT_GIT_BEHAVIOR, EXACT_GIT_BEHAVIOR_ENV_VAR, warn_exact_git_behavior
from gitbolt.exceptions import GitExitingException

_GIT_DATE_PATTERN: re.Pattern[bytes] = re.compile(rb"(?P<seconds>\d+) (?P<sign>[+-])(?P<offset>\d+)")
"""
The date of an author/committer line in a commit object: Unix seconds, a space, then the offset from UTC as:

``+HHMM`` or ``-HHMM``

git reads the offset as a number, so it may have fewer or more digits: ``+530`` is ``+0530``.
"""

_LOOSE_GIT_DATE_PATTERN: re.Pattern[bytes] = re.compile(
    rb"[ \t\r\n]*(?P<seconds>-?\d+)(?:[ \t\r\n]*(?P<sign>[+-])(?P<offset>\d+)|(?=[ \t\r\n]|$))")
"""
What can be read at the start of a malformed date. Like git, it allows any whitespace before the seconds and the offset,
and anything after them. Unlike git, it also reads seconds before 1970 and seconds without an offset.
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
                          email_end_pattern: bytes = b"> ",
                          exact_git_behavior: bool = EXACT_GIT_BEHAVIOR, source: str | None = None) -> "GitRawActor":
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

            >>> GitRawActor.from_commit_bytes(b"Suhas <sss@ss.ss> 1780211249", exact_git_behavior=False)
            Traceback (most recent call last):
            gitbolt.exceptions.GitExitingException: ValueError: Malformed author/committer date: b'1780211249'. Set GB_EXACT_GIT_UNSAFE_BEHAVE=1 to read it anyway.

        :param commit_bytes: author/committer value of a commit object.
        :param email_start_pattern: bytes that separate the name from the email. Marks the email's beginning.
        :param email_end_pattern: bytes that separate the email from the date. Marks the email's ending.
        :param exact_git_behavior: read a bad date instead of refusing it, with a ``GitExactBehaviorWarning``. Its instant
            is kept, in UTC if the offset can't be read. A date whose instant can't be read is 1970-01-01. Defaults to
            ``EXACT_GIT_BEHAVIOR``.
        :param source: what the value was read from, such as ``author of commit <hash>``, to name in the error or
            warning. ``None`` names nothing.
        :returns: the parsed name, email and time.
        :raises GitExitingException: without ``exact_git_behavior``, with the ``ERR_DATA_FORMAT_ERR`` exit code, when
            ``email_end_pattern`` is missing, when the date isn't ``<unix-seconds> <+|-HHMM>``, or when its instant or
            offset is out of the range ``datetime`` can hold.
        """
        email_pattern_start_index = commit_bytes.find(email_start_pattern)
        name = commit_bytes[:email_pattern_start_index]
        email_start_index = email_pattern_start_index+len(email_start_pattern)
        email_end_index = commit_bytes.rfind(email_end_pattern)
        if email_end_index != -1:
            time_bytes = commit_bytes[email_end_index+len(email_end_pattern):]
            return GitRawActor(name, commit_bytes[email_start_index:email_end_index],
                               _parse_git_date(time_bytes, exact_git_behavior, source))
        # The space after the email is missing. git ends the email at the last ">" anyway.
        before_date, _, time_bytes = commit_bytes.rpartition(email_end_pattern.rstrip())
        time = _refuse_or_read_bad_git_date("No space after the email of author/committer", commit_bytes,
                                            ValueError(commit_bytes), time_bytes, exact_git_behavior, source)
        return GitRawActor(name, before_date[email_start_index:], time)


def _parse_git_date(time_bytes: bytes, exact_git_behavior: bool = EXACT_GIT_BEHAVIOR,
                    source: str | None = None) -> datetime.datetime:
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

        >>> _parse_git_date(b"1700001000 0530", exact_git_behavior=False)
        Traceback (most recent call last):
        gitbolt.exceptions.GitExitingException: ValueError: Malformed author/committer date: b'1700001000 0530'. Set GB_EXACT_GIT_UNSAFE_BEHAVE=1 to read it anyway.

      * An offset of a day or more is refused, as ``datetime`` can't hold it:

        >>> _parse_git_date(b"1700001000 +2400", exact_git_behavior=False)
        Traceback (most recent call last):
        gitbolt.exceptions.GitExitingException: ValueError: Out of range author/committer date: b'1700001000 +2400'. Set GB_EXACT_GIT_UNSAFE_BEHAVE=1 to read it anyway.

    :param time_bytes: the date, as stored after the email on an author/committer line.
    :param exact_git_behavior: read a bad date with ``_read_bad_git_date()`` and a ``GitExactBehaviorWarning``, instead of
        refusing it. Defaults to ``EXACT_GIT_BEHAVIOR``.
    :param source: what the date was read from, to name in the error or warning. ``None`` names nothing.
    :returns: an aware ``datetime`` of the stored instant in the stored offset.
    :raises GitExitingException: without ``exact_git_behavior``, with the ``ERR_DATA_FORMAT_ERR`` exit code, when
        ``time_bytes`` isn't ``<unix-seconds> <+|-HHMM>``, or when its instant or offset is out of the range
        ``datetime`` can hold.
    """
    date_match = _GIT_DATE_PATTERN.fullmatch(time_bytes)
    if date_match is None:
        return _refuse_or_read_bad_git_date("Malformed author/committer date", time_bytes, ValueError(time_bytes),
                                            time_bytes, exact_git_behavior, source)
    try:
        return _instant_in_offset(date_match["seconds"], date_match["sign"], date_match["offset"])
    except (ValueError, OverflowError) as e:
        return _refuse_or_read_bad_git_date("Out of range author/committer date", time_bytes, e, time_bytes,
                                            exact_git_behavior, source)


def _instant_in_offset(seconds: bytes, sign: bytes, offset: bytes) -> datetime.datetime:
    """
    Get the instant that is ``seconds`` after 1970-01-01 UTC, in the time zone of ``offset``.

    Examples:

      * The instant keeps its Unix time and gets the offset:

        >>> _instant_in_offset(b"0", b"+", b"0530").isoformat()
        '1970-01-01T05:30:00+05:30'

      * An offset of a day or more is refused:

        >>> _instant_in_offset(b"0", b"+", b"2400")  # doctest: +ELLIPSIS
        Traceback (most recent call last):
        ValueError: offset must be a timedelta strictly between ...

    :param seconds: Unix seconds, as decimal digits that may follow a ``-``.
    :param sign: ``+`` for east of UTC, ``-`` for west.
    :param offset: decimal digits whose last two are minutes and the others hours.
    :returns: an aware ``datetime``.
    :raises ValueError: when the offset is a day or more, or when a number has more digits than Python converts.
    :raises OverflowError: when a number or the instant is too large for ``datetime``.
    """
    hours, minutes = divmod(int(offset), 100)
    from_utc = datetime.timedelta(hours=hours, minutes=minutes)
    # Not fromtimestamp(), as its range depends on the platform: Windows refuses years after 3000.
    instant = _EPOCH + datetime.timedelta(seconds=int(seconds))
    return instant.astimezone(datetime.timezone(-from_utc if sign == b"-" else from_utc))


def _refuse_or_read_bad_git_date(problem: str, value: bytes, cause: Exception, time_bytes: bytes,
                                 exact_git_behavior: bool, source: str | None) -> datetime.datetime:
    """
    Read a bad date with a warning if exact git behavior is on, and refuse it otherwise.

    Examples:

      * The refusal names the source and the environment variable:

        >>> _refuse_or_read_bad_git_date("Bad date", b"5 x", ValueError(), b"5 x", False, "author of commit abc")
        Traceback (most recent call last):
        gitbolt.exceptions.GitExitingException: ValueError: Bad date in author of commit abc: b'5 x'. Set GB_EXACT_GIT_UNSAFE_BEHAVE=1 to read it anyway.

      * With exact git behavior, the warning says how the date was read:

        >>> import warnings as _warnings
        >>> with _warnings.catch_warnings(record=True) as _caught:
        ...     _warnings.simplefilter("always")
        ...     _refuse_or_read_bad_git_date("Bad date", b"5 x", ValueError(), b"5 x", True, None).isoformat()
        '1970-01-01T00:00:05+00:00'
        >>> print(_caught[0].message)
        Bad date: b'5 x'. Read the date as 1970-01-01T00:00:05+00:00.

    :param problem: what is wrong, to start the error or warning with.
    :param value: the bad value, to show in the error or warning.
    :param cause: the error to raise the refusal from.
    :param time_bytes: the date to read.
    :param exact_git_behavior: read the date instead of refusing it.
    :param source: what the value was read from. ``None`` names nothing.
    :returns: what ``_read_bad_git_date()`` can read of the date.
    :raises GitExitingException: with the ``ERR_DATA_FORMAT_ERR`` exit code, without ``exact_git_behavior``.
    """
    where = "" if source is None else f" in {source}"
    if not exact_git_behavior:
        raise GitExitingException(f"{problem}{where}: {value!r}. Set {EXACT_GIT_BEHAVIOR_ENV_VAR}=1 to read it anyway.",
                                  exit_code=ERR_DATA_FORMAT_ERR) from cause
    read = _read_bad_git_date(time_bytes)
    warn_exact_git_behavior(f"{problem}{where}: {value!r}. Read the date as {read.isoformat()}.")
    return read


def _read_bad_git_date(time_bytes: bytes) -> datetime.datetime:
    """
    Get what can be read of a date that is malformed or out of range.

    It keeps more than git, which shows 1970-01-01 for a date without a valid offset or before 1970.

    Examples:

      * The instant and the offset are kept when both can be read, as git does:

        >>> _read_bad_git_date(b" 1313584730  +0530 junk").isoformat()
        '2011-08-17T18:08:50+05:30'

      * The instant is kept in UTC when the offset is missing or impossible:

        >>> _read_bad_git_date(b"1313584730").isoformat()
        '2011-08-17T12:38:50+00:00'

        >>> _read_bad_git_date(b"1313584730 +051800").isoformat()
        '2011-08-17T12:38:50+00:00'

      * A time before 1970 is kept:

        >>> _read_bad_git_date(b"-100 +0000").isoformat()
        '1969-12-31T23:58:20+00:00'

      * An instant that can't be read, or that ``datetime`` can't hold, gives 1970-01-01:

        >>> _read_bad_git_date(b"17000010x0 +0530").isoformat()
        '1970-01-01T00:00:00+00:00'

        >>> _read_bad_git_date(b"99999999999999999999 +0000").isoformat()
        '1970-01-01T00:00:00+00:00'

    :param time_bytes: the date, as stored after the email on an author/committer line.
    :returns: an aware ``datetime``.
    """
    date_match = _LOOSE_GIT_DATE_PATTERN.match(time_bytes)
    if date_match is None:
        return _EPOCH
    offsets = [(b"+", b"0000")]
    if date_match["sign"] is not None:
        offsets.insert(0, (date_match["sign"], date_match["offset"]))
    for sign, offset in offsets:
        try:
            return _instant_in_offset(date_match["seconds"], sign, offset)
        except (ValueError, OverflowError):
            continue  # try the instant in UTC, if that wasn't it
    return _EPOCH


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

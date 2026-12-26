#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the models of the git session utilities.
"""
import datetime
from pathlib import Path

import pytest
from vt.utils.errors.error_specs import ERR_DATA_FORMAT_ERR

from gitbolt.exceptions import GitExitingException
from gitbolt.subprocess.impl.simple import SimpleGitCommand
from gitbolt.subprocess.utils.models import GitRawActor
from gitbolt.subprocess.utils.session import cat_file_commit_data

SECONDS = 1700001000
"""
A commit time: 2023-11-14T22:30:00Z.
"""

IDENT = b"Ann Author <ann@example.com> "
"""
An author/committer value up to its date.
"""


class TestGitRawActorTime:
    """
    ``GitRawActor.time`` is the stored instant in the stored offset.

    The offsets cover east, west, zero, half and quarter hours and both extremes, so at least one of them differs from
    the time zone of whatever machine runs the tests.
    """

    @pytest.mark.parametrize(
        ("offset", "expected_offset"),
        [
            (b"+0000", datetime.timedelta(0)),
            (b"-0000", datetime.timedelta(0)),
            (b"+0530", datetime.timedelta(hours=5, minutes=30)),
            (b"+0545", datetime.timedelta(hours=5, minutes=45)),
            (b"-0700", -datetime.timedelta(hours=7)),
            (b"-0930", -datetime.timedelta(hours=9, minutes=30)),
            (b"+1400", datetime.timedelta(hours=14)),
            (b"-1200", -datetime.timedelta(hours=12)),
            (b"+0575", datetime.timedelta(hours=6, minutes=15)),
            (b"+530", datetime.timedelta(hours=5, minutes=30)),
            (b"-5", -datetime.timedelta(minutes=5)),
            (b"+2359", datetime.timedelta(hours=23, minutes=59)),
        ],
    )
    def test_keeps_instant_and_offset(self, offset: bytes, expected_offset: datetime.timedelta):
        actor = GitRawActor.from_commit_bytes(IDENT + str(SECONDS).encode() + b" " + offset)
        assert actor.time.timestamp() == SECONDS
        assert actor.time.utcoffset() == expected_offset

    def test_wall_time_is_in_the_stored_offset(self):
        actor = GitRawActor.from_commit_bytes(IDENT + b"1700001000 +0530")
        assert actor.time.replace(tzinfo=None) == datetime.datetime(2023, 11, 15, 4, 0, 0)

    def test_epoch(self):
        actor = GitRawActor.from_commit_bytes(IDENT + b"0 +0000")
        assert actor.time == datetime.datetime(1970, 1, 1, tzinfo=datetime.UTC)

    def test_far_future(self):
        """
        The range is that of ``datetime`` on every platform, although Windows can't convert times after the year 3000.
        """
        actor = GitRawActor.from_commit_bytes(IDENT + b"48283776000 +0530")
        assert actor.time == datetime.datetime(3500, 1, 20, tzinfo=datetime.UTC)

    def test_name_and_email_are_kept(self):
        actor = GitRawActor.from_commit_bytes(b"Ann Q. Author <ann@example.com> 1700001000 +0530")
        assert actor.name == b"Ann Q. Author"
        assert actor.email == b"ann@example.com"

    @pytest.mark.parametrize(
        "date",
        [
            b"1700001000",
            b"",
            b"+0530",
            b"1700001000 0530",
            b"1700001000 +05:30",
            b"1700001000 +",
            b"1700001000  +0530",
            b"1700001000 +0530 ",
            b"1700001000 +0530\n",
            b"-1700001000 +0530",
            b"17000010x0 +0530",
            b"1700001000 UTC",
        ],
    )
    def test_refuses_a_malformed_date(self, date: bytes):
        with pytest.raises(GitExitingException, match="Malformed author/committer date") as exc_info:
            GitRawActor.from_commit_bytes(IDENT + date)
        assert exc_info.value.exit_code == ERR_DATA_FORMAT_ERR

    @pytest.mark.parametrize(
        "date",
        [
            b"1700001000 +2400",
            b"1700001000 -9999",
            b"1313584730 +051800",
            b"1700001000 +99999999999999999999",
            b"253402300800 +0000",
            b"99999999999999999999 +0000",
        ],
    )
    def test_refuses_an_out_of_range_date(self, date: bytes):
        with pytest.raises(GitExitingException, match="Out of range author/committer date") as exc_info:
            GitRawActor.from_commit_bytes(IDENT + date)
        assert exc_info.value.exit_code == ERR_DATA_FORMAT_ERR


class TestGitRawActorRoundTrip:
    """
    A commit rebuilt from its parsed author and committer is the same commit, on every machine.

    A commit is rewritten or re-created by writing the parsed times back through ``GIT_AUTHOR_DATE`` and
    ``GIT_COMMITTER_DATE``. A time that moved by the machine's offset would change the commit's hash.
    """

    @pytest.mark.parametrize("date", ["1700001000 +0000", "1700001000 +0530", "1700001000 -0700"])
    def test_rebuilt_commit_has_the_same_hash(self, repo_local: Path, date: str):
        git = SimpleGitCommand(repo_local)
        tree = git.subcmd_unchecked().run(["write-tree"], text=True).stdout.strip()
        original = (
            git.git_envs_override(
                GIT_AUTHOR_NAME="Ann Author",
                GIT_AUTHOR_EMAIL="ann@example.com",
                GIT_AUTHOR_DATE=date,
                GIT_COMMITTER_NAME="Cam Committer",
                GIT_COMMITTER_EMAIL="cam@example.com",
                GIT_COMMITTER_DATE=date,
            )
            .subcmd_unchecked()
            .run(["commit-tree", tree, "-m", "msg"], text=True)
            .stdout.strip()
        )
        with git.session(cat_file=["cat-file", "--batch"]) as ses:
            commit = cat_file_commit_data(ses.commands.cat_file, original.encode())
        for actor in (commit.author, commit.committer):
            assert actor.time.timestamp() == SECONDS
        rebuilt = (
            git.git_envs_override(
                GIT_AUTHOR_NAME=commit.author.name.decode(),
                GIT_AUTHOR_EMAIL=commit.author.email.decode(),
                GIT_AUTHOR_DATE=commit.author.time,
                GIT_COMMITTER_NAME=commit.committer.name.decode(),
                GIT_COMMITTER_EMAIL=commit.committer.email.decode(),
                GIT_COMMITTER_DATE=commit.committer.time,
            )
            .subcmd_unchecked()
            .run(["commit-tree", tree, "-m", "msg"], text=True)
            .stdout.strip()
        )
        assert rebuilt == original

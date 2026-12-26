#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the models of the git session utilities.
"""
import datetime
import warnings
from pathlib import Path

import pytest
from vt.utils.errors.error_specs import ERR_DATA_FORMAT_ERR

from gitbolt.exceptions import GitExactBehaviorWarning, GitExitingException
from gitbolt.subprocess.impl.simple import SimpleGitCommand
from gitbolt.subprocess.utils.models import GitRawActor
from gitbolt.subprocess.utils.session import cat_file_commit_data, parse_cat_file_commit_data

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
        refusal = "Malformed author/committer date.*GB_EXACT_GIT_UNSAFE_BEHAVE=1"
        with pytest.raises(GitExitingException, match=refusal) as exc_info:
            GitRawActor.from_commit_bytes(IDENT + date, exact_git_behavior=False)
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
            b"9" * 5000 + b" +0000",
            b"1700001000 +" + b"9" * 5000,
        ],
    )
    def test_refuses_an_out_of_range_date(self, date: bytes):
        refusal = "Out of range author/committer date.*GB_EXACT_GIT_UNSAFE_BEHAVE=1"
        with pytest.raises(GitExitingException, match=refusal) as exc_info:
            GitRawActor.from_commit_bytes(IDENT + date, exact_git_behavior=False)
        assert exc_info.value.exit_code == ERR_DATA_FORMAT_ERR


class TestExactGitBehavior:
    """
    With exact git behavior, a bad date is read with a warning instead of being refused.
    """

    @pytest.mark.parametrize(
        ("date", "expected_seconds"),
        [
            (b"1313584730 +051800", 1313584730),
            (b"1700001000 +2400", SECONDS),
            (b"1700001000", SECONDS),
            (b"1700001000 0530", SECONDS),
            (b"1700001000 UTC", SECONDS),
            (b"-100 +0000", -100),
            (b"", 0),
            (b"17000010x0 +0530", 0),
            (b"99999999999999999999 +0000", 0),
            (b"253402300800 +0000", 0),
            (b"9" * 5000, 0),
            (b"-" + b"9" * 5000 + b" +0000", 0),
            (b"1700001000 +" + b"9" * 5000, SECONDS),
        ],
    )
    def test_reads_a_bad_date_in_utc_with_a_warning(self, date: bytes, expected_seconds: int):
        with pytest.warns(GitExactBehaviorWarning) as caught:
            actor = GitRawActor.from_commit_bytes(IDENT + date, exact_git_behavior=True)
        assert actor.time == datetime.datetime.fromtimestamp(0, datetime.UTC) + datetime.timedelta(
            seconds=expected_seconds
        )
        assert actor.time.utcoffset() == datetime.timedelta(0)
        assert repr(date) in str(caught[0].message)
        assert f"Read the date as {actor.time.isoformat()}." in str(caught[0].message)

    @pytest.mark.parametrize("date", [b" 1700001000 +0530", b"1700001000  +0530", b"1700001000+0530",
                                      b"1700001000 +0530 junk"])
    def test_a_date_with_wrong_spacing_keeps_its_offset(self, date: bytes):
        with pytest.warns(GitExactBehaviorWarning, match="Malformed author/committer date"):
            actor = GitRawActor.from_commit_bytes(IDENT + date, exact_git_behavior=True)
        assert actor.time.isoformat() == "2023-11-15T04:00:00+05:30"

    @pytest.mark.parametrize(
        ("value", "expected_time"),
        [
            (b"Ann <a@b>1700001000 +0530", "2023-11-15T04:00:00+05:30"),
            (b"Ann <a@b>", "1970-01-01T00:00:00+00:00"),
        ],
    )
    def test_the_email_ends_at_its_bracket_without_a_space_after_it(self, value: bytes, expected_time: str):
        with pytest.raises(GitExitingException, match="No space after the email") as exc_info:
            GitRawActor.from_commit_bytes(value, exact_git_behavior=False)
        assert exc_info.value.exit_code == ERR_DATA_FORMAT_ERR
        with pytest.warns(GitExactBehaviorWarning, match="No space after the email"):
            actor = GitRawActor.from_commit_bytes(value, exact_git_behavior=True)
        assert (actor.name, actor.email, actor.time.isoformat()) == (b"Ann", b"a@b", expected_time)

    def test_each_commit_is_warned_about_at_the_callers_line(self):
        """
        Python shows a repeated warning once, so the text must differ between commits with the same bad date.
        """
        ident = IDENT + b"1313584730 +051800"
        content = b"tree " + b"a" * 40 + b"\nauthor " + ident + b"\ncommitter " + ident + b"\n\nmsg\n"
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("default")
            for commit_hash in (b"1" * 40, b"2" * 40):
                parse_cat_file_commit_data(commit_hash, content, exact_git_behavior=True)
        assert [str(warning.message).split(":")[0] for warning in caught] == [
            f"Out of range author/committer date in {role} of commit {digit * 40}"
            for digit in "12" for role in ("author", "committer")
        ]
        assert {Path(warning.filename) for warning in caught} == {Path(__file__)}

    def test_a_good_date_is_read_without_a_warning(self, recwarn):
        actor = GitRawActor.from_commit_bytes(IDENT + b"1700001000 +0530", exact_git_behavior=True)
        assert actor.time.isoformat() == "2023-11-15T04:00:00+05:30"
        assert not recwarn.list

    def test_the_rest_of_the_commit_is_read(self, repo_local: Path):
        """
        A commit with an impossible offset, as in the history of ``psf/requests``, is refused unless exact git behavior
        is on.
        """
        git = SimpleGitCommand(repo_local)
        run = git.subcmd_unchecked().run
        tree = run(["write-tree"]).stdout.strip()
        ident = b"Ann Author <ann@example.com> 1313584730 +051800"
        content = b"tree " + tree + b"\nauthor " + ident + b"\ncommitter " + ident + b"\n\nmsg\n"
        commit_hash = run(["hash-object", "-t", "commit", "-w", "--literally", "--stdin"], _input=content).stdout.strip()
        with git.session(cat_file=["cat-file", "--batch"]) as ses:
            with pytest.raises(GitExitingException, match="Out of range author/committer date"):
                cat_file_commit_data(ses.commands.cat_file, commit_hash, exact_git_behavior=False)
            with pytest.warns(GitExactBehaviorWarning) as caught:
                commit = cat_file_commit_data(ses.commands.cat_file, commit_hash, exact_git_behavior=True)
        assert len(caught) == 2  # the author's date and the committer's
        assert commit.tree_hash == tree
        assert commit.message == b"msg\n"
        assert commit.author.time.timestamp() == commit.committer.time.timestamp() == 1313584730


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

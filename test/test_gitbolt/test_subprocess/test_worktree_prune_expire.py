#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the ``datetime`` that a caller gives to ``git worktree prune`` as ``expire``.
"""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from gitbolt.subprocess.impl.simple import SimpleGitCommand
from gitbolt.subprocess.worktree import format_expiry_date

IST = timezone(timedelta(hours=5, minutes=30))


def seconds_read_by_git(expiry_date: str) -> int:
    """
    Get the time that git reads from an expiry date. ``git worktree prune --expire`` reads it with the same parser.
    """
    git = SimpleGitCommand().git_opts_override(c={"x.y": expiry_date})
    result = git.subcmd_unchecked().run(
        ["config", "--get", "--type=expiry-date", "x.y"], text=True
    )
    return int(result.stdout)


class TestGitReadsTheSameTime:
    @pytest.mark.parametrize(
        "date",
        [
            datetime(2026, 3, 5, 10, tzinfo=timezone.utc),
            datetime(2026, 3, 5, 10, tzinfo=IST),
            datetime(2026, 3, 5, 10, tzinfo=timezone(-timedelta(hours=3, minutes=30))),
            datetime(2026, 12, 25, 23, 59, 59, tzinfo=IST),
            datetime(1970, 1, 1, tzinfo=timezone.utc),
            datetime(2100, 1, 2, tzinfo=timezone.utc),
            datetime(9999, 12, 31, tzinfo=timezone.utc),
        ],
        ids=str,
    )
    def test_with_a_timezone(self, date: datetime):
        assert seconds_read_by_git(format_expiry_date(date)) == date.timestamp()

    @pytest.mark.parametrize("month", [1, 7])
    def test_without_a_timezone(self, month: int):
        """
        Git takes an ISO 8601 date without an offset as local time too, in summer and in winter.
        """
        date = datetime(2026, month, 5, 10)
        assert seconds_read_by_git(format_expiry_date(date)) == seconds_read_by_git(
            date.isoformat()
        )

    def test_without_the_fraction_of_a_second(self):
        date = datetime(2026, 3, 5, 10, 0, 0, 999_999, tzinfo=timezone.utc)
        assert seconds_read_by_git(format_expiry_date(date)) == 1772704800


@pytest.mark.parametrize(
    "date",
    [
        datetime.min,
        datetime.min.replace(tzinfo=timezone.utc),
        datetime(1969, 12, 31, 23, 59, 59, tzinfo=timezone.utc),
    ],
    ids=str,
)
def test_a_time_before_1970_is_refused(date: datetime):
    with pytest.raises(ValueError, match="is out of range for an expiry date.$"):
        format_expiry_date(date)


class TestPrune:
    """
    The linked worktree is gone and was last used on 1 April 2026.
    """

    @pytest.fixture
    def entry(self, repo_local: Path, repo_root: Path) -> Path:
        """
        :return: what the repository keeps about the linked worktree until it is pruned.
        """
        SimpleGitCommand(repo_local).subcmd_unchecked().run(
            ["worktree", "add", "--orphan", "-b", "linked", str(repo_root / "linked")]
        )
        (repo_root / "linked").rename(repo_root / "moved-away")
        entry = repo_local / ".git" / "worktrees" / "linked"
        last_used = datetime(2026, 4, 1, tzinfo=timezone.utc).timestamp()
        os.utime(entry / "index", (last_used, last_used))
        return entry

    @pytest.mark.parametrize("tz", [None, timezone.utc, IST])
    def test_keeps_a_worktree_used_after_the_date(
        self, repo_local: Path, entry: Path, tz: timezone | None
    ):
        """
        With day and month swapped, 5 March would be 3 May, and the worktree would be pruned.
        """
        git = SimpleGitCommand(repo_local)
        git.worktree_subcmd().prune_subcmd().prune(
            expire=datetime(2026, 3, 5, tzinfo=tz)
        )
        assert entry.exists()

    @pytest.mark.parametrize("tz", [None, timezone.utc, IST])
    def test_removes_a_worktree_used_before_the_date(
        self, repo_local: Path, entry: Path, tz: timezone | None
    ):
        """
        With day and month swapped, 3 May would be 5 March, and the worktree would be kept.
        """
        git = SimpleGitCommand(repo_local)
        git.worktree_subcmd().prune_subcmd().prune(
            expire=datetime(2026, 5, 3, tzinfo=tz)
        )
        assert not entry.exists()

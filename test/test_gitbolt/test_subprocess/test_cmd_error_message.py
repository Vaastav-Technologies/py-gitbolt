#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the message of the ``GitCmdException`` that a failed git command raises.
"""

from pathlib import Path
from typing import Any

import pytest

from gitbolt.subprocess.exceptions import GitCmdException
from gitbolt.subprocess.impl.simple import SimpleGitCommand

NO_SUCH_REV: list[str] = ["rev-parse", "--verify", "nope"]
STDERR: str = "fatal: Needed a single revision\n"


@pytest.fixture
def git(repo_local, monkeypatch: pytest.MonkeyPatch) -> SimpleGitCommand:
    monkeypatch.setenv("LC_ALL", "C")  # git translates its messages, and the tests compare them
    return SimpleGitCommand(Path(repo_local))


def _error(git: SimpleGitCommand, args: list[str], **kwargs: Any) -> GitCmdException:
    with pytest.raises(GitCmdException) as e:
        git.subcmd_unchecked().run(args, **kwargs)
    return e.value


class TestMessage:
    @pytest.mark.parametrize("text", [True, False])
    def test_is_what_git_wrote(self, git: SimpleGitCommand, text: bool):
        error = _error(git, NO_SUCH_REV, text=text)
        assert str(error) == f"CalledProcessError: {STDERR}"
        assert error.exit_code == 128

    def test_is_the_same_for_a_typed_command(self, git: SimpleGitCommand):
        with pytest.raises(GitCmdException) as e:
            git.hash_object_subcmd().hash_object(git.root_dir / "nope")
        assert str(e.value).startswith("CalledProcessError: fatal: ")

    @pytest.mark.parametrize("text", [True, False])
    def test_is_the_default_one_when_stderr_is_not_captured(self, git: SimpleGitCommand, text: bool):
        message = str(_error(git, NO_SUCH_REV, text=text, capture_output=False))
        assert message.startswith("CalledProcessError: Command ")
        assert message.endswith(" returned non-zero exit status 128.")

    @pytest.mark.parametrize("text", [True, False])
    def test_is_the_default_one_when_git_wrote_nothing(self, git: SimpleGitCommand, text: bool):
        """
        ``--quiet`` makes git fail without a word.
        """
        message = str(_error(git, [*NO_SUCH_REV[:2], "--quiet", "nope"], text=text))
        assert message.endswith(" returned non-zero exit status 1.")


def test_stderr_stays_as_git_gave_it(git: SimpleGitCommand):
    assert _error(git, NO_SUCH_REV).called_process_error.stderr == STDERR.encode()

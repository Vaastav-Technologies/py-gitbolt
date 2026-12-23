#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the ``env`` that a caller gives to ``run()`` and ``popen()``.
"""

from collections.abc import Iterator, Mapping
from typing import override

import pytest

from gitbolt.subprocess.impl.simple import CLISimpleGitCommand, SimpleGitCommand

SEEN_ENV: dict[str, str] = {
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "x.y",
    "GIT_CONFIG_VALUE_0": "seen",
}
"""
Env vars that add the git config ``x.y=seen``, so ``git config --get x.y`` tells whether git got them.
"""

GITS: list[SimpleGitCommand] = [
    SimpleGitCommand(),
    SimpleGitCommand().git_envs_override(GIT_TRACE=False),
    CLISimpleGitCommand(envs={}),
    CLISimpleGitCommand(envs={"GIT_TRACE": "0"}),
]
"""
``Git``s without env vars of their own, and with some.
"""


class PlainMapping(Mapping[str, str]):
    """
    A mapping with nothing but what ``Mapping`` asks for: unlike ``dict``, it has no ``|``.
    """

    def __init__(self, items: dict[str, str]):
        self._items = items

    @override
    def __getitem__(self, key: str) -> str:
        return self._items[key]

    @override
    def __iter__(self) -> Iterator[str]:
        return iter(self._items)

    @override
    def __len__(self) -> int:
        return len(self._items)


@pytest.mark.parametrize("git", GITS)
class TestEnvReachesGit:
    def test_from_any_mapping(self, git: SimpleGitCommand):
        """
        ``subprocess.run()`` takes any mapping as ``env`` too.
        """
        result = git.subcmd_unchecked().run(
            ["config", "--get", "x.y"], env=PlainMapping(SEEN_ENV), text=True, check=False
        )
        assert result.stdout == "seen\n"

    def test_from_run(self, git: SimpleGitCommand):
        result = git.subcmd_unchecked().run(
            ["config", "--get", "x.y"], env=SEEN_ENV, text=True, check=False
        )
        assert result.stdout == "seen\n"

    def test_from_popen(self, git: SimpleGitCommand):
        with git.subcmd_unchecked().popen(
            ["config", "--get", "x.y"], env=SEEN_ENV, text=True
        ) as process:
            stdout, _ = process.communicate()
        assert stdout == "seen\n"


class TestGitEnvs:
    @pytest.mark.parametrize("extra", [{}, {"GIT_EDITOR": "vi"}])
    def test_are_the_extra_ones_when_the_git_has_none(self, extra: dict[str, str]):
        assert SimpleGitCommand().subcmd_unchecked().git_envs(extra) == extra

    def test_are_none_without_any(self):
        """
        ``None`` lets git inherit the whole environment.
        """
        assert SimpleGitCommand().subcmd_unchecked().git_envs() is None

    @pytest.mark.parametrize("extra", [None, {}])
    def test_are_those_of_the_git_without_extra_ones(self, extra: dict[str, str] | None):
        git = SimpleGitCommand().git_envs_override(GIT_EDITOR="vi")
        assert git.subcmd_unchecked().git_envs(extra) == {"GIT_EDITOR": "vi"}

    def test_prefer_the_extra_ones(self):
        git = SimpleGitCommand().git_envs_override(GIT_EDITOR="vi", GIT_PAGER="less")
        envs = git.subcmd_unchecked().git_envs({"GIT_EDITOR": "nano"})
        assert envs == {"GIT_EDITOR": "nano", "GIT_PAGER": "less"}

    def test_do_not_change_the_given_ones(self):
        own, extra = {"GIT_PAGER": "less"}, {"GIT_EDITOR": "nano"}
        CLISimpleGitCommand(envs=own).subcmd_unchecked().git_envs(extra)
        assert (own, extra) == ({"GIT_PAGER": "less"}, {"GIT_EDITOR": "nano"})

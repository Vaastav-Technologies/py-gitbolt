#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the proxy env vars. They are checked by the names git gets, as on Windows, where env var names ignore case, a
run can't tell ``HTTP_PROXY`` from ``http_proxy``.
"""

import pytest
from vt.utils.commons.commons.core_py import UNSET

from gitbolt.models import GitEnvVars
from gitbolt.subprocess.impl.simple import CLISimpleGitCommand, SimpleGitCommand

NAMES: list[tuple[str, str]] = [
    ("HTTP_PROXY", "http_proxy"),
    ("HTTPS_PROXY", "https_proxy"),
    ("ALL_PROXY", "all_proxy"),
    ("NO_PROXY", "no_proxy"),
]
"""
Each name in gitbolt, with the env var that git gets.
"""


@pytest.mark.parametrize("name, git_name", NAMES)
@pytest.mark.parametrize("git", [SimpleGitCommand(), CLISimpleGitCommand()])
class TestProxyOverride:
    def test_is_given_in_lower_case(self, git: SimpleGitCommand, name: str, git_name: str):
        overridden = git.git_envs_override(**{name: "p:1"})  # type: ignore[arg-type]  # names are data here
        assert overridden.build_git_envs() == {git_name: "p:1"}

    def test_is_kept_by_a_later_override(self, git: SimpleGitCommand, name: str, git_name: str):
        overridden = git.git_envs_override(**{name: "p:1"}).git_envs_override(GIT_EDITOR="vi")  # type: ignore[arg-type]  # as above
        assert overridden.build_git_envs() == {git_name: "p:1", "GIT_EDITOR": "vi"}

    def test_is_replaced_by_a_later_one(self, git: SimpleGitCommand, name: str, git_name: str):
        overridden = git.git_envs_override(**{name: "p:1"}).git_envs_override(**{name: "p:2"})  # type: ignore[arg-type]  # as above
        assert overridden.build_git_envs() == {git_name: "p:2"}

    def test_is_dropped_by_unset(self, git: SimpleGitCommand, name: str, git_name: str):
        overridden = git.git_envs_override(**{name: "p:1"}).git_envs_override(**{name: UNSET})  # type: ignore[arg-type]  # as above
        assert overridden.build_git_envs() == {}


@pytest.mark.parametrize("name", ["GIT_HTTP_PROXY", "GIT_HTTPS_PROXY"])
def test_names_that_git_does_not_read_are_gone(name: str):
    assert name not in GitEnvVars.__annotations__


class TestPlainEnvironments:
    """
    Plain environments go to git as they are, with no name changed.
    """

    def test_from_the_factory_are_not_translated(self):
        git = CLISimpleGitCommand(envs={"HTTP_PROXY": "p:1"})
        assert git.build_git_envs() == {"HTTP_PROXY": "p:1"}

    def test_from_a_run_are_not_translated(self):
        git = SimpleGitCommand().git_envs_override(GIT_EDITOR="vi")
        envs = git.subcmd_unchecked().git_envs({"HTTP_PROXY": "p:1"})
        assert envs == {"GIT_EDITOR": "vi", "HTTP_PROXY": "p:1"}

#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the trace env vars: each is a known name of ``GitEnvVars``, so that no override loses it.
"""

from pathlib import Path

import pytest

from gitbolt.models import GitEnvVars, GitLogEnvVars
from gitbolt.subprocess.impl.simple import SimpleGitCommand


@pytest.mark.parametrize("name", list(GitLogEnvVars.__annotations__))
class TestEachLogEnvVar:
    def test_is_a_git_env_var(self, name: str):
        assert name in GitEnvVars.__annotations__

    def test_is_kept_by_a_later_override(self, name: str):
        git = SimpleGitCommand().git_envs_override(**{name: "1"})  # type: ignore[arg-type]  # names are data here
        assert git.git_envs_override(GIT_ADVICE=False).build_git_envs() == {name: "1", "GIT_ADVICE": "False"}


@pytest.mark.parametrize("name", [
    "GIT_TRACE",
    "GIT_TRACE_SETUP",
    "GIT_TRACE_PERFORMANCE",
    "GIT_TRACE_PACKET",
    "GIT_TRACE_PACK_ACCESS",
    "GIT_TRACE_SHALLOW",
    "GIT_TRACE_CURL",
    "GIT_REDACT_COOKIES",
])
def test_name_is_documented(name: str):
    assert name in GitLogEnvVars.__annotations__


@pytest.mark.parametrize("value, text", [
    (True, "True"),
    (False, "False"),
    (0, "0"),
    (2, "2"),
    (9, "9"),
    (Path("trace.log"), "trace.log"),
])
def test_values_are_given_as_text(value, text: str):
    assert SimpleGitCommand().git_envs_override(GIT_TRACE_CURL=value).build_git_envs() == {"GIT_TRACE_CURL": text}

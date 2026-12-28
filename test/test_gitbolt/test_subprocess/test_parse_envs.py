#!/usr/bin/env python3
# coding=utf-8

"""
Tests for reading the env vars that git gets back into ``GitEnvVars``, with the types it declares (#156).
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from gitbolt.exceptions import GitUnreadablePropsException
from gitbolt.subprocess.impl.simple import CLISimpleGitCommand, SimpleGitCommand
from gitbolt.subprocess.utils.envs import parse_git_envs


class TestConverting:
    @pytest.mark.parametrize(
        "name, text, value",
        [
            ("GIT_AUTHOR_NAME", "Ann", "Ann"),
            ("GIT_AUTHOR_DATE", "1700000000 +0000", "1700000000 +0000"),
            ("GIT_DIR", "repo/.git", Path("repo/.git")),
            ("GIT_NAMESPACE", "team", "team"),
            ("GIT_SHALLOW_FILE", "shallow", Path("shallow")),
            ("GIT_LITERAL_PATHSPECS", "1", 1),
            ("GIT_GLOB_PATHSPECS", "0", 0),
            ("GIT_NOGLOB_PATHSPECS", "yes", True),
            ("GIT_ICASE_PATHSPECS", "off", False),
            ("GIT_NO_LAZY_FETCH", "1", 1),
            ("GIT_OPTIONAL_LOCKS", "0", 0),
            ("GIT_EXEC_PATH", "libexec/git-core", Path("libexec/git-core")),
            ("GIT_ATTR_SOURCE", "HEAD", "HEAD"),
            ("GNUPGHOME", "gpg", Path("gpg")),
            ("GIT_TRACE", "1", 1),
            ("GIT_TRACE", "9", 9),
            ("GIT_TRACE", "0", 0),
            ("GIT_TRACE", "true", True),
            ("GIT_TRACE", "trace.log", Path("trace.log")),
            ("GIT_NO_REPLACE_OBJECTS", "1", 1),
            ("GIT_NO_REPLACE_OBJECTS", "0", False),
            ("GIT_NO_REPLACE_OBJECTS", "2", True),
            ("GIT_NO_REPLACE_OBJECTS", "False", False),
            ("GIT_CONFIG_NOSYSTEM", "Yes", True),
            ("GIT_ADVICE", "0", 0),
            ("GIT_ADVICE", "off", False),
            ("GIT_TERMINAL_PROMPT", "1", 1),
            ("GIT_TERMINAL_PROMPT", "", False),
        ],
    )
    def test_a_value_gets_the_type_of_its_field(self, name: str, text: str, value: Any):
        assert parse_git_envs({name: text}) == {name: value}

    @pytest.mark.parametrize(
        "name, text",
        [
            ("GIT_ADVICE", "maybe"),
            ("GIT_NO_REPLACE_OBJECTS", "maybe"),
            ("GIT_CONFIG_NOSYSTEM", "x"),
        ],
    )
    def test_refuses_a_value_that_fits_no_type_of_its_field(self, name: str, text: str):
        with pytest.raises(GitUnreadablePropsException) as e:
            parse_git_envs({name: text})
        assert str(e.value) == (
            f"Can't read '{name}={text}' back into props: "
            "the value doesn't fit the type that GitEnvVars declares for it."
        )


class TestNames:
    def test_leaves_out_env_vars_that_gitenvvars_doesnt_name(self):
        assert parse_git_envs({"PATH": "/bin", "LANG": "C", "GIT_X": "1"}) == {}

    @pytest.mark.parametrize("name", ["https_proxy", "HTTPS_PROXY"])
    def test_reads_a_proxy_env_var_in_either_case(self, name: str):
        assert parse_git_envs({name: "proxy:8080"}) == {"HTTPS_PROXY": "proxy:8080"}


class TestReadingWhatGitboltGives:
    """
    What gitbolt gives git as env vars reads back with the types of ``GitEnvVars``.
    """

    def test_overrides_read_back(self):
        date = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
        git = SimpleGitCommand().git_envs_override(
            GIT_DIR=Path("repo/.git"),
            GIT_AUTHOR_NAME="Ann",
            GIT_AUTHOR_DATE=date,
            GIT_TRACE=True,
            GIT_NO_REPLACE_OBJECTS=False,
            HTTPS_PROXY="proxy:8080",
        )
        envs = git.build_git_envs()
        assert envs is not None
        assert parse_git_envs(envs) == {
            "GIT_DIR": Path("repo/.git"),
            "GIT_AUTHOR_NAME": "Ann",
            "GIT_AUTHOR_DATE": str(date),
            "GIT_TRACE": True,
            "GIT_NO_REPLACE_OBJECTS": False,
            "HTTPS_PROXY": "proxy:8080",
        }

    @pytest.mark.parametrize("prefer_cli", [True, False])
    def test_an_override_cant_remove_a_raw_env_var(self, prefer_cli: bool):
        from vt.utils.commons.commons.core_py import UNSET

        git = CLISimpleGitCommand(
            envs={"GIT_TRACE": "1", "PATH": "/bin"}, prefer_cli=prefer_cli
        ).git_envs_override(GIT_TRACE=UNSET)
        envs = git.build_git_envs()
        assert envs is not None
        assert parse_git_envs(envs) == {"GIT_TRACE": 1}

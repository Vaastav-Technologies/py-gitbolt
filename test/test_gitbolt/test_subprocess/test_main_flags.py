#!/usr/bin/env python3
# coding=utf-8

"""
Tests for ``False`` as the value of the main options and of the env vars of git.
"""

import pytest
from vt.utils.commons.commons.core_py import UNSET, Unset

from gitbolt.subprocess.impl.simple import CLISimpleGitCommand, SimpleGitCommand

FLAGS: list[str] = [
    "paginate",
    "no_pager",
    "bare",
    "no_replace_objects",
    "no_lazy_fetch",
    "no_optional_locks",
    "no_advice",
    "literal_pathspecs",
    "glob_pathspecs",
    "noglob_pathspecs",
    "icase_pathspecs",
]


@pytest.mark.parametrize("flag", FLAGS)
@pytest.mark.parametrize("git", [SimpleGitCommand(), CLISimpleGitCommand()])
class TestFlag:
    def test_is_passed_when_true(self, git: SimpleGitCommand, flag: str):
        args = git.git_opts_override(**{flag: True}).build_main_cmd_args()  # type: ignore[arg-type]  # names are data here
        assert args == [f"--{flag.replace('_', '-')}"]

    @pytest.mark.parametrize("value", [False, None, UNSET])
    def test_is_left_out_otherwise(self, git: SimpleGitCommand, flag: str, value: bool | None | Unset):
        assert git.git_opts_override(**{flag: value}).build_main_cmd_args() == []  # type: ignore[arg-type]  # as above

    @pytest.mark.parametrize("value", [False, UNSET])
    def test_undoes_an_earlier_true(self, git: SimpleGitCommand, flag: str, value: bool | Unset):
        earlier = git.git_opts_override(**{flag: True}, namespace="ns")  # type: ignore[arg-type]  # as above
        later = earlier.git_opts_override(**{flag: value})  # type: ignore[arg-type]  # as above
        assert later.build_main_cmd_args() == ["--namespace", "ns"]

    def test_can_be_set_again_after_false(self, git: SimpleGitCommand, flag: str):
        off = git.git_opts_override(**{flag: False})  # type: ignore[arg-type]  # as above
        args = off.git_opts_override(**{flag: True}).build_main_cmd_args()  # type: ignore[arg-type]  # as above
        assert args == [f"--{flag.replace('_', '-')}"]


@pytest.mark.parametrize("prefer_cli", [True, False])
def test_false_keeps_a_flag_given_as_plain_opts(prefer_cli: bool):
    git = CLISimpleGitCommand(opts=["--no-pager"], prefer_cli=prefer_cli)
    assert git.git_opts_override(no_pager=False).build_main_cmd_args() == ["--no-pager"]


@pytest.mark.parametrize(
    "name",
    ["GIT_ADVICE", "GIT_TERMINAL_PROMPT", "GIT_CONFIG_NOSYSTEM", "GIT_TRACE", "GIT_NO_REPLACE_OBJECTS"],
)
def test_env_vars_pass_false_on(name: str):
    git = SimpleGitCommand().git_envs_override(**{name: False})  # type: ignore[arg-type]  # names are data here
    assert git.build_git_envs() == {name: "False"}


@pytest.mark.parametrize("value, content", [(True, "original"), (False, "original"), (UNSET, "replacement")])
def test_git_ignores_replacements_whenever_the_env_var_is_set(repo_local, value: bool | Unset, content: str):
    """
    ``False`` turns ``GIT_NO_REPLACE_OBJECTS`` on too, as the docs of ``GitEnvVars`` warn. ``UNSET`` undoes it.
    """
    git = SimpleGitCommand(repo_local)
    hash_object = git.writing_hash_object_subcmd()
    original = hash_object.hash_object(stdin=b"original", w=True)
    replacement = hash_object.hash_object(stdin=b"replacement", w=True)
    git.subcmd_unchecked().run(["replace", original, replacement])
    overridden = git.git_envs_override(GIT_NO_REPLACE_OBJECTS=True).git_envs_override(GIT_NO_REPLACE_OBJECTS=value)
    assert overridden.subcmd_unchecked().run(["cat-file", "-p", original], text=True).stdout == content

#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the boolean main options of git, and for the env var that git takes as on whenever it is set.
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


class TestNoReplaceObjectsEnvVar:
    @pytest.mark.parametrize("value, envs", [
        (True, {"GIT_NO_REPLACE_OBJECTS": "True"}),
        (1, {"GIT_NO_REPLACE_OBJECTS": "1"}),
        (False, {}),
        (UNSET, {}),
    ])
    def test_is_set_only_to_turn_it_on(self, value, envs: dict[str, str]):
        git = SimpleGitCommand().git_envs_override(GIT_NO_REPLACE_OBJECTS=value)
        assert git.build_git_envs() == envs

    def test_false_undoes_an_earlier_true(self):
        git = SimpleGitCommand().git_envs_override(GIT_NO_REPLACE_OBJECTS=True, GIT_EDITOR="vi")
        assert git.git_envs_override(GIT_NO_REPLACE_OBJECTS=False).build_git_envs() == {"GIT_EDITOR": "vi"}

    @pytest.mark.parametrize("value, content", [(True, "original"), (False, "replacement"), (UNSET, "replacement")])
    def test_is_obeyed_by_git(self, repo_local, value, content: str):
        git = SimpleGitCommand(repo_local)
        hash_object = git.writing_hash_object_subcmd()
        original = hash_object.hash_object(stdin=b"original", w=True)
        replacement = hash_object.hash_object(stdin=b"replacement", w=True)
        git.subcmd_unchecked().run(["replace", original, replacement])
        overridden = git.git_envs_override(GIT_NO_REPLACE_OBJECTS=value)
        assert overridden.subcmd_unchecked().run(["cat-file", "-p", original], text=True).stdout == content


@pytest.mark.parametrize("prefer_cli", [True, False])
def test_false_keeps_what_was_given_as_plain_opts_and_envs(prefer_cli: bool):
    git = CLISimpleGitCommand(
        opts=["--no-pager"], envs={"GIT_NO_REPLACE_OBJECTS": "1"}, prefer_cli=prefer_cli
    )
    overridden = git.git_opts_override(no_pager=False).git_envs_override(GIT_NO_REPLACE_OBJECTS=False)
    assert overridden.build_main_cmd_args() == ["--no-pager"]
    assert overridden.build_git_envs() == {"GIT_NO_REPLACE_OBJECTS": "1"}


@pytest.mark.parametrize("name", ["GIT_ADVICE", "GIT_TERMINAL_PROMPT", "GIT_CONFIG_NOSYSTEM", "GIT_TRACE"])
def test_other_boolean_env_vars_still_pass_false(name: str):
    git = SimpleGitCommand().git_envs_override(**{name: False})  # type: ignore[arg-type]  # names are data here
    assert git.build_git_envs() == {name: "False"}

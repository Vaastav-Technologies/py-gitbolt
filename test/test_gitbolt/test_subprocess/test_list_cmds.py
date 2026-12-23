#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the ``list_cmds`` main option.
"""

from collections.abc import Sequence

import pytest
from vt.utils.commons.commons.core_py import UNSET, Unset

from gitbolt.subprocess.impl.simple import SimpleGitCommand


@pytest.mark.parametrize("groups, args", [
    (["main"], ["--list-cmds=main"]),
    (["builtins", "nohelpers"], ["--list-cmds=builtins,nohelpers"]),
    (("main", "others", "alias"), ["--list-cmds=main,others,alias"]),
])
def test_groups_are_one_argument(groups: Sequence[str], args: list[str]):
    assert SimpleGitCommand().git_opts_override(list_cmds=groups).build_main_cmd_args() == args


@pytest.mark.parametrize("groups", [[], None, UNSET])
def test_no_groups_leave_the_option_out(groups: Sequence[str] | None | Unset):
    assert SimpleGitCommand().git_opts_override(list_cmds=groups).build_main_cmd_args() == []


def _listed(*groups: str) -> set[str]:
    git = SimpleGitCommand().git_opts_override(list_cmds=groups)
    return set(git.subcmd_unchecked().run([], text=True).stdout.splitlines())


def test_git_lists_the_group():
    assert "add" in _listed("main")


def test_git_applies_every_group():
    """
    ``nohelpers`` takes the ``--`` helpers, like ``submodule--helper``, out of the group before it.
    """
    helpers = {name for name in _listed("builtins") if "--" in name}
    assert helpers
    assert _listed("builtins", "nohelpers") == _listed("builtins") - helpers


def test_options_apply_only_when_set_before_list_cmds(repo_local):
    in_repo = SimpleGitCommand().git_opts_override(C=[repo_local])
    in_repo.subcmd_unchecked().run(["config", "alias.gitbolt-test", "status"])

    before = in_repo.git_opts_override(list_cmds=["alias"])
    after = SimpleGitCommand().git_opts_override(list_cmds=["alias"]).git_opts_override(C=[repo_local])

    assert "gitbolt-test" in before.subcmd_unchecked().run([], text=True).stdout.splitlines()
    assert "gitbolt-test" not in after.subcmd_unchecked().run([], text=True).stdout.splitlines()

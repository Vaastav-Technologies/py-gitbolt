#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the ``Git`` that ``gitbolt.get_git_command()`` builds from its ``opts`` and ``envs``.
"""

import pytest

import gitbolt
from gitbolt.subprocess.impl.simple import CLISimpleGitCommand

OPTS_CASES: list[list[str]] = [
    [],
    ["--no-pager"],
    ["--no-pager", "--no-replace-objects"],
    ["--no-pager", "--git-dir=.", "--no-replace-objects"],
]
"""
Main git options to pass as ``opts``. ``[]`` is given on purpose: it is not "no opts".
"""

ENVS_CASES: list[dict[str, str]] = [
    {},
    {"GIT_AUTHOR_NAME": "suhas"},
    {"GIT_AUTHOR_NAME": "suhas", "GIT_AUTHOR_EMAIL": "ss@ss.ss"},
]
"""
Env vars to pass as ``envs``. ``{}`` is given on purpose: it is not "no envs".
"""


class TestGetGitCommandReturnsCLIGit:
    @pytest.mark.parametrize("opts", OPTS_CASES)
    def test_when_opts_are_given(self, opts: list[str]):
        assert isinstance(gitbolt.get_git_command(opts=opts), CLISimpleGitCommand)

    @pytest.mark.parametrize("envs", ENVS_CASES)
    def test_when_envs_are_given(self, envs: dict[str, str]):
        assert isinstance(gitbolt.get_git_command(envs=envs), CLISimpleGitCommand)

    @pytest.mark.parametrize("opts", OPTS_CASES)
    @pytest.mark.parametrize("envs", ENVS_CASES)
    def test_when_opts_and_envs_are_given(self, opts: list[str], envs: dict[str, str]):
        assert isinstance(
            gitbolt.get_git_command(opts=opts, envs=envs), CLISimpleGitCommand
        )


class TestGetGitCommandReturnsNonCLIGit:
    def test_when_neither_opts_nor_envs_are_given(self):
        assert not isinstance(gitbolt.get_git_command(), CLISimpleGitCommand)


class TestGetGitCommandPassesEnvs:
    @pytest.mark.parametrize("envs", ENVS_CASES)
    def test_envs_are_kept_without_opts(self, envs: dict[str, str]):
        assert gitbolt.get_git_command(envs=envs).build_git_envs() == envs

    @pytest.mark.parametrize("opts", OPTS_CASES)
    @pytest.mark.parametrize("envs", ENVS_CASES)
    def test_envs_are_kept_with_opts(self, opts: list[str], envs: dict[str, str]):
        assert gitbolt.get_git_command(opts=opts, envs=envs).build_git_envs() == envs

    @pytest.mark.parametrize("opts", [None, *OPTS_CASES])
    def test_no_envs_build_none(self, opts: list[str] | None):
        """
        ``None`` envs let git inherit the whole environment.
        """
        assert gitbolt.get_git_command(opts=opts).build_git_envs() is None


class TestGetGitCommandPassesOpts:
    @pytest.mark.parametrize("opts", OPTS_CASES)
    def test_opts_are_kept_without_envs(self, opts: list[str]):
        assert gitbolt.get_git_command(opts=opts).build_main_cmd_args() == opts

    @pytest.mark.parametrize("opts", OPTS_CASES)
    @pytest.mark.parametrize("envs", ENVS_CASES)
    def test_opts_are_kept_with_envs(self, opts: list[str], envs: dict[str, str]):
        assert (
            gitbolt.get_git_command(opts=opts, envs=envs).build_main_cmd_args() == opts
        )

    @pytest.mark.parametrize("envs", [None, *ENVS_CASES])
    def test_no_opts_build_no_args(self, envs: dict[str, str] | None):
        assert gitbolt.get_git_command(envs=envs).build_main_cmd_args() == []


def test_public_command_types():
    from gitbolt import CanOverrideGitEnvs, GitCommand, HashObject, Worktree, WritingHashObject
    from gitbolt import base
    from gitbolt.subprocess import base as subprocess_base

    assert CanOverrideGitEnvs is base.CanOverrideGitEnvs
    assert GitCommand is subprocess_base.GitCommand
    assert HashObject is base.HashObject
    assert Worktree is base.Worktree
    assert WritingHashObject is base.WritingHashObject

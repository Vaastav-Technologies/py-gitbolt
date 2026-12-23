#!/usr/bin/env python3
# coding=utf-8

"""
Tests for Git command that the users get from calling factories.
"""
import pytest

import gitbolt
from gitbolt.subprocess.impl.simple import CLISimpleGitCommand, SimpleGitCommand


class TestCLIGitReturned:
    @pytest.mark.parametrize("opts", [[],
                                      ["--no-pager"],
                                      ["--no-pager", "--no-replace-objects"],
                                      ["--no-pager", "--git-dir=.", "--no-replace-objects"]])
    def test_cli_git_if_opts_provided(self, opts: list[str]):
        assert isinstance(gitbolt.get_git_command(opts=opts), CLISimpleGitCommand)

    @pytest.mark.parametrize("envs", [{"GIT_AUTHOR_NAME": "suhas"},
                                      {},
                                      {"GIT_AUTHOR_NAME": "suhas", "GIT_AUTHOR_EMAIL": "ss@ss.ss"},])
    def test_cli_git_if_envs_provided(self, envs: dict[str, str]):
        assert isinstance(gitbolt.get_git_command(envs=envs), CLISimpleGitCommand)

    @pytest.mark.parametrize("opts, envs", [([], {"GIT_AUTHOR_NAME": "suhas"}),
                                      (["--no-pager", "--git-dir=.", "--no-replace-objects"], {}),
                                      (["--no-pager", "--no-replace-objects"], {"GIT_AUTHOR_NAME": "suhas", "GIT_AUTHOR_EMAIL": "ss@ss.ss"}),])
    def test_cli_git_if_both_provided(self, opts: list[str], envs: dict[str, str]):
        assert isinstance(gitbolt.get_git_command(opts=opts, envs=envs), CLISimpleGitCommand)

def test_no_cli_returned_when_both_opts_envs_none():
    assert isinstance(gitbolt.get_git_command(), SimpleGitCommand)

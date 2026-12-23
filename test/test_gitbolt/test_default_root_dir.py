#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the directory that a ``Git`` uses when it is given none.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

import gitbolt
from gitbolt.subprocess.impl.simple import CLISimpleGitCommand, SimpleGitCommand

FACTORIES: list[Callable[..., SimpleGitCommand]] = [
    gitbolt.get_git,
    gitbolt.get_git_command,
    lambda *root: gitbolt.get_git_command(*root, opts=["--no-pager"]),
    SimpleGitCommand,
    CLISimpleGitCommand,
]
"""
Everything that makes a ``Git`` from an optional directory.
"""


@pytest.mark.parametrize("factory", FACTORIES)
class TestRootDir:
    def test_is_the_working_directory_of_the_call(
        self, factory: Callable[..., SimpleGitCommand], tmp_path: Path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        assert factory().root_dir == Path.cwd()

    def test_reaches_the_subcommands(
        self, factory: Callable[..., SimpleGitCommand], tmp_path: Path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        git = factory()
        assert git.ls_tree_subcmd().root_dir == Path.cwd()
        assert git.subcmd_unchecked().root_dir == Path.cwd()

    def test_stays_when_the_working_directory_changes_later(
        self, factory: Callable[..., SimpleGitCommand], tmp_path: Path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        git, before = factory(), Path.cwd()
        (tmp_path / "other").mkdir()
        monkeypatch.chdir(tmp_path / "other")
        assert git.git_opts_override(no_advice=True).root_dir == before

    def test_is_the_given_one(
        self, factory: Callable[..., SimpleGitCommand], tmp_path: Path
    ):
        assert factory(tmp_path).root_dir == tmp_path

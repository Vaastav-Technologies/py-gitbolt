#!/usr/bin/env python3
# coding=utf-8

"""
Tests for finding and removing the ``-C`` main options, when a ``-C`` may also be another option's value (#30).
"""

from pathlib import Path

import pytest

from gitbolt.subprocess.impl.simple import CLISimpleGitCommand
from gitbolt.subprocess.utils.main_cmd import (
    GIT_MAIN_OPTS_WITH_VALUE,
    git_main_opts_clean_cap_c,
    git_main_opts_has_cap_c,
)



def test_the_options_with_a_value_are_those_of_git():
    """
    git 2.53.0's ``handle_options()`` takes the next argument as the value of exactly these main options.
    """
    assert GIT_MAIN_OPTS_WITH_VALUE == {
        "-C",
        "-c",
        "--config-env",
        "--git-dir",
        "--work-tree",
        "--namespace",
        "--attr-source",
        "--shallow-file",
    }


class TestCleaning:
    @pytest.mark.parametrize(
        "opts, cleaned",
        [
            (["-c", "-C", "-C", "x"], ["-c", "-C"]),
            (["--config-env", "-C", "-C", "x"], ["--config-env", "-C"]),
            (["--git-dir", "-C", "-C", "x"], ["--git-dir", "-C"]),
            (["--work-tree", "-C", "-C", "x"], ["--work-tree", "-C"]),
            (["--namespace", "-C", "-C", "x"], ["--namespace", "-C"]),
            (["--attr-source", "-C", "-C", "x"], ["--attr-source", "-C"]),
            (["--shallow-file", "-C", "-C", "x"], ["--shallow-file", "-C"]),
        ],
    )
    def test_keeps_a_cap_c_that_is_the_value_of_another_option(
        self, opts: list[str], cleaned: list[str]
    ):
        assert git_main_opts_clean_cap_c(opts) == cleaned

    @pytest.mark.parametrize(
        "opts, cleaned",
        [
            (["-C", "-C", "--no-pager"], ["--no-pager"]),
            (
                ["--no-pager", "-C", "-C", "-C", "subdir", "--bare"],
                ["--no-pager", "--bare"],
            ),
        ],
    )
    def test_removes_a_cap_c_whose_value_is_cap_c(
        self, opts: list[str], cleaned: list[str]
    ):
        assert git_main_opts_clean_cap_c(opts) == cleaned

    @pytest.mark.parametrize("opts", [["-C"], ["--no-pager", "-C"], ["-C", "a", "-C"]])
    def test_keeps_a_trailing_cap_c_for_git_to_refuse(self, opts: list[str]):
        assert git_main_opts_clean_cap_c(opts)[-1] == "-C"

    def test_doesnt_change_the_given_list(self):
        opts = ["-C", "a", "--no-pager"]
        git_main_opts_clean_cap_c(opts)
        assert opts == ["-C", "a", "--no-pager"]

    def test_options_with_a_value_after_equals_take_no_separate_value(self):
        assert git_main_opts_clean_cap_c(["--exec-path=/x", "-C", "a"]) == [
            "--exec-path=/x"
        ]


class TestFinding:
    @pytest.mark.parametrize(
        "opts, has_cap_c",
        [
            (["-C", "a"], True),
            (["--no-pager", "-C", "a"], True),
            (["-c", "-C"], False),
            (["--namespace", "-C"], False),
            (["-C"], False),
            ([], False),
        ],
    )
    def test_counts_only_a_cap_c_option_with_a_value(
        self, opts: list[str], has_cap_c: bool
    ):
        assert git_main_opts_has_cap_c(opts) is has_cap_c


def test_options_with_a_value_are_the_ones_git_reads():
    assert GIT_MAIN_OPTS_WITH_VALUE == {
        "-C",
        "-c",
        "--config-env",
        "--git-dir",
        "--work-tree",
        "--namespace",
        "--attr-source",
        "--shallow-file",
    }


class TestCommandLine:
    @pytest.mark.parametrize("prefer_cli", [True, False])
    def test_a_raw_cap_c_value_of_namespace_drops_no_structured_cap_c(
        self, prefer_cli: bool
    ):
        git = CLISimpleGitCommand(
            opts=["--namespace", "-C"], prefer_cli=prefer_cli
        ).git_opts_override(C=[Path("a")])
        assert git_main_opts_has_cap_c(git.build_main_cmd_args())
        assert "a" in git.build_main_cmd_args()

    def test_a_raw_cap_c_value_of_c_doesnt_fail(self):
        git = CLISimpleGitCommand(opts=["-c", "-C", "-C", "x"]).git_opts_override(
            C=[Path("a")]
        )
        assert git.build_main_cmd_args() == ["-c", "-C", "-C", "a"]

    def test_git_runs_in_the_structured_cap_c_next_to_a_raw_namespace_of_cap_c(
        self, repo_root: Path, repo_local: Path
    ):
        elsewhere = repo_root / "elsewhere"
        elsewhere.mkdir()
        git = CLISimpleGitCommand(
            elsewhere, opts=["--namespace", "-C"], prefer_cli=True
        ).git_opts_override(C=[repo_local])
        top_level = (
            git.subcmd_unchecked()
            .run(["rev-parse", "--show-toplevel"], text=True)
            .stdout.strip()
        )
        assert Path(top_level).resolve() == repo_local.resolve()

#!/usr/bin/env python3
# coding=utf-8

"""
Tests for reading git's main options back into ``GitOpts``, as git 2.53.0 applies them (#156).
"""

from pathlib import Path
from typing import Any

import pytest

from gitbolt.exceptions import GitUnreadablePropsException
from gitbolt.subprocess.impl.simple import CLISimpleGitCommand, SimpleGitCommand
from gitbolt.subprocess.utils.main_cmd import parse_git_main_opts


class TestEachOption:
    @pytest.mark.parametrize(
        "flag, field",
        [
            ("--bare", "bare"),
            ("--no-replace-objects", "no_replace_objects"),
            ("--no-lazy-fetch", "no_lazy_fetch"),
            ("--no-optional-locks", "no_optional_locks"),
            ("--no-advice", "no_advice"),
            ("--literal-pathspecs", "literal_pathspecs"),
            ("--glob-pathspecs", "glob_pathspecs"),
            ("--noglob-pathspecs", "noglob_pathspecs"),
            ("--icase-pathspecs", "icase_pathspecs"),
            ("-p", "paginate"),
            ("--paginate", "paginate"),
            ("-P", "no_pager"),
            ("--no-pager", "no_pager"),
        ],
    )
    def test_a_flag_is_true(self, flag: str, field: str):
        assert parse_git_main_opts([flag]) == {field: True}

    @pytest.mark.parametrize(
        "args, field, value",
        [
            (["--git-dir", "g"], "git_dir", Path("g")),
            (["--git-dir=g"], "git_dir", Path("g")),
            (["--work-tree", "w"], "work_tree", Path("w")),
            (["--work-tree=w"], "work_tree", Path("w")),
            (["--namespace", "n"], "namespace", "n"),
            (["--namespace=n"], "namespace", "n"),
            (["--attr-source", "HEAD~1"], "attr_source", "HEAD~1"),
            (["--attr-source=HEAD~1"], "attr_source", "HEAD~1"),
            (["--exec-path=/x"], "exec_path", Path("/x")),
        ],
    )
    def test_a_valued_option_takes_its_value_in_either_form(
        self, args: list[str], field: str, value: Any
    ):
        assert parse_git_main_opts(args) == {field: value}

    def test_a_single_valued_option_keeps_its_last_value(self):
        assert parse_git_main_opts(["--namespace", "a", "--namespace=b"]) == {
            "namespace": "b"
        }

    @pytest.mark.parametrize(
        "param, config",
        [
            ("a.b", {"a.b": True}),
            ("a.b=", {"a.b": ""}),
            ("a.b=v", {"a.b": "v"}),
            ("a.b=x=y", {"a.b": "x=y"}),
        ],
    )
    def test_c_sets_a_config_key(self, param: str, config: dict[str, Any]):
        assert parse_git_main_opts(["-c", param]) == {"c": config}

    def test_config_env_keeps_the_env_var_name(self):
        assert parse_git_main_opts(["--config-env=a.b=ENV"]) == {
            "config_env": {"a.b": "ENV"}
        }


class TestCombining:
    def test_c_adds_up_key_by_key_and_the_last_value_wins(self):
        assert parse_git_main_opts(["-c", "a.x=1", "-c", "a.y=2", "-c", "a.x=3"]) == {
            "c": {"a.x": "3", "a.y": "2"}
        }

    @pytest.mark.parametrize(
        "args, expected",
        [
            (
                ["-c", "a.b=1", "--config-env", "a.b=ENV"],
                {"config_env": {"a.b": "ENV"}},
            ),
            (["--config-env", "a.b=ENV", "-c", "a.b=1"], {"c": {"a.b": "1"}}),
        ],
    )
    def test_a_key_set_by_c_and_config_env_is_the_one_set_last(
        self, args: list[str], expected: dict[str, Any]
    ):
        assert parse_git_main_opts(args) == expected

    def test_every_cap_c_is_kept_in_order_an_empty_one_too(self):
        assert parse_git_main_opts(["-C", "a", "-C", "", "-C", "b"]) == {
            "C": [Path("a"), Path(""), Path("b")]
        }

    def test_a_cap_c_that_is_another_options_value_isnt_a_directory(self):
        assert parse_git_main_opts(["--namespace", "-C", "-C", "x"]) == {
            "namespace": "-C",
            "C": [Path("x")],
        }

    @pytest.mark.parametrize(
        "args, expected",
        [
            (["-p", "-P"], {"no_pager": True}),
            (["-P", "-p"], {"paginate": True}),
            (["--no-pager", "--paginate", "--no-pager"], {"no_pager": True}),
        ],
    )
    def test_paginate_and_no_pager_are_one_setting(
        self, args: list[str], expected: dict[str, Any]
    ):
        assert parse_git_main_opts(args) == expected

    def test_no_literal_pathspecs_cancels_literal_pathspecs(self):
        assert (
            parse_git_main_opts(["--literal-pathspecs", "--no-literal-pathspecs"]) == {}
        )

    def test_nothing_after_list_cmds_applies(self):
        assert parse_git_main_opts(
            ["-C", "a", "--list-cmds=main", "-C", "b", "--frobnicate"]
        ) == {"C": [Path("a")], "list_cmds": ["main"]}

    def test_an_empty_list_cmds_is_one_empty_group(self):
        assert parse_git_main_opts(["--list-cmds="]) == {"list_cmds": [""]}


class TestRefusing:
    def test_message_names_the_value_and_the_reason(self):
        with pytest.raises(GitUnreadablePropsException) as e:
            parse_git_main_opts(["--shallow-file", "f"])
        assert (
            str(e.value)
            == "Can't read '--shallow-file' back into props: GitOpts has no field for it."
        )

    @pytest.mark.parametrize(
        "args, value, reason",
        [
            (["--shallow-file", "f"], "--shallow-file", "GitOpts has no field for it"),
            (["--frobnicate"], "--frobnicate", "git has no such main option"),
            (["--bare=yes"], "--bare=yes", "git has no such main option"),
            (["--list-cmds"], "--list-cmds", "git has no such main option"),
            (["-c"], "-c", "it takes a value, and none is given"),
            (["--no-pager", "-C"], "-C", "it takes a value, and none is given"),
            (
                ["status"],
                "status",
                "git takes it for the subcommand, not for a main option",
            ),
            (
                ["--config-env", "a.b"],
                "a.b",
                "git needs <name>=<envvar>, with an env var name",
            ),
            (
                ["--config-env=a.b="],
                "a.b=",
                "git needs <name>=<envvar>, with an env var name",
            ),
        ],
    )
    def test_refuses_what_gitopts_cant_hold_or_git_refuses(
        self, args: list[str], value: str, reason: str
    ):
        with pytest.raises(GitUnreadablePropsException) as e:
            parse_git_main_opts(args)
        assert (e.value.value, e.value.reason) == (value, reason)

    @pytest.mark.parametrize(
        "option",
        [
            "--exec-path",
            "--html-path",
            "--man-path",
            "--info-path",
            "--help",
            "-h",
            "--version",
            "-v",
        ],
    )
    def test_refuses_an_option_on_which_git_prints_and_exits(self, option: str):
        with pytest.raises(GitUnreadablePropsException) as e:
            parse_git_main_opts([option])
        assert e.value.reason == (
            "git prints a value and exits on it, without running the subcommand"
        )


class TestReadingWhatGitboltGives:
    """
    What gitbolt puts on the command line reads back to the options git applies.
    """

    def test_every_structured_option_reads_back(self):
        git = SimpleGitCommand().git_opts_override(
            C=[Path("a"), Path("b")],
            c={"x.y": "1", "x.t": True, "x.e": False},
            config_env={"x.z": "ENV"},
            exec_path=Path("/x"),
            no_pager=True,
            git_dir=Path("g"),
            work_tree=Path("w"),
            namespace="n",
            bare=True,
            no_replace_objects=True,
            no_lazy_fetch=True,
            no_optional_locks=True,
            no_advice=True,
            literal_pathspecs=True,
            glob_pathspecs=True,
            noglob_pathspecs=True,
            icase_pathspecs=True,
            attr_source="HEAD",
        )
        assert parse_git_main_opts(git.build_main_cmd_args()) == {
            "C": [Path("a"), Path("b")],
            "c": {"x.y": "1", "x.t": True, "x.e": ""},
            "config_env": {"x.z": "ENV"},
            "exec_path": Path("/x"),
            "no_pager": True,
            "git_dir": Path("g"),
            "work_tree": Path("w"),
            "namespace": "n",
            "bare": True,
            "no_replace_objects": True,
            "no_lazy_fetch": True,
            "no_optional_locks": True,
            "no_advice": True,
            "literal_pathspecs": True,
            "glob_pathspecs": True,
            "noglob_pathspecs": True,
            "icase_pathspecs": True,
            "attr_source": "HEAD",
        }

    def test_a_false_flag_isnt_on_the_command_line(self):
        git = (
            SimpleGitCommand()
            .git_opts_override(bare=True)
            .git_opts_override(bare=False)
        )
        assert parse_git_main_opts(git.build_main_cmd_args()) == {}

    @pytest.mark.parametrize("prefer_cli", [True, False])
    def test_an_override_cant_remove_a_raw_option(self, prefer_cli: bool):
        from vt.utils.commons.commons.core_py import UNSET

        git = CLISimpleGitCommand(
            opts=["-c", "a.b=1", "--bare"], prefer_cli=prefer_cli
        ).git_opts_override(c={"a.b": UNSET}, bare=False)
        assert parse_git_main_opts(git.build_main_cmd_args()) == {
            "c": {"a.b": "1"},
            "bare": True,
        }

    @pytest.mark.parametrize(
        "prefer_cli, expected",
        [(True, {"no_pager": True}), (False, {"paginate": True})],
    )
    def test_the_preferred_side_of_paginate_and_no_pager_wins(
        self, prefer_cli: bool, expected: dict[str, Any]
    ):
        git = CLISimpleGitCommand(opts=["-P"], prefer_cli=prefer_cli).git_opts_override(
            paginate=True
        )
        assert parse_git_main_opts(git.build_main_cmd_args()) == expected

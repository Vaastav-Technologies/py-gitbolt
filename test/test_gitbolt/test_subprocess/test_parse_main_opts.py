#!/usr/bin/env python3
# coding=utf-8

"""
Tests for reading git's main options, as given, into ``GitReadOpts`` (#156).
"""

from pathlib import Path
from typing import Any

import pytest
from vt.utils.commons.commons.core_py import UNSET

from gitbolt.exceptions import GitUnreadablePropsException
from gitbolt.subprocess.constants import (
    GIT_MAIN_OPT_CLI_ALIASES,
    GIT_MAIN_OPT_CLI_NAMES,
    GIT_MAIN_OPT_FLAG_FIELDS,
)
from gitbolt.subprocess.impl.simple import CLISimpleGitCommand, SimpleGitCommand
from gitbolt.subprocess.utils.main_cmd import (
    parse_git_main_read_opts,
    read_git_main_read_opts,
)

_NAMES = GIT_MAIN_OPT_CLI_NAMES
_ALIASES = GIT_MAIN_OPT_CLI_ALIASES


class TestEachOption:
    @pytest.mark.parametrize(
        "flag, field",
        [(_NAMES[field], field) for field in sorted(GIT_MAIN_OPT_FLAG_FIELDS)]
        + [(alias, field) for field, alias in sorted(_ALIASES.items())],
    )
    def test_a_flag_is_true(self, flag: str, field: str):
        assert parse_git_main_read_opts([flag]) == {field: True}

    @pytest.mark.parametrize(
        "args, field, value",
        [
            ([_NAMES.git_dir, "g"], "git_dir", Path("g")),
            ([f"{_NAMES.git_dir}=g"], "git_dir", Path("g")),
            ([_NAMES.work_tree, "w"], "work_tree", Path("w")),
            ([f"{_NAMES.work_tree}=w"], "work_tree", Path("w")),
            ([_NAMES.namespace, "n"], "namespace", "n"),
            ([f"{_NAMES.namespace}=n"], "namespace", "n"),
            ([_NAMES.attr_source, "HEAD~1"], "attr_source", "HEAD~1"),
            ([f"{_NAMES.attr_source}=HEAD~1"], "attr_source", "HEAD~1"),
            ([f"{_NAMES.exec_path}=/x"], "exec_path", Path("/x")),
            ([_NAMES.shallow_file, "f"], "shallow_file", Path("f")),
        ],
    )
    def test_a_valued_option_takes_its_value_in_each_form(
        self, args: list[str], field: str, value: Any
    ):
        assert parse_git_main_read_opts(args) == {field: value}

    def test_a_bare_exec_path_is_get_exec_path(self):
        assert parse_git_main_read_opts([_NAMES.exec_path]) == {"get_exec_path": True}

    def test_a_bare_exec_path_and_one_with_a_path_are_both_kept(self):
        assert parse_git_main_read_opts(
            [_NAMES.exec_path, f"{_NAMES.exec_path}=/x"]
        ) == {
            "get_exec_path": True,
            "exec_path": Path("/x"),
        }

    def test_a_single_valued_option_keeps_its_last_value(self):
        assert parse_git_main_read_opts(
            [_NAMES.namespace, "a", f"{_NAMES.namespace}=b"]
        ) == {"namespace": "b"}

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
        assert parse_git_main_read_opts([_NAMES.c, param]) == {"c": config}

    def test_config_env_keeps_the_env_var_name(self):
        assert parse_git_main_read_opts([f"{_NAMES.config_env}=a.b=ENV"]) == {
            "config_env": {"a.b": "ENV"}
        }


class TestEveryOptionIsReadAsGiven:
    def test_c_adds_up_key_by_key_and_a_key_keeps_its_last_value(self):
        c = _NAMES.c
        assert parse_git_main_read_opts([c, "a.b=1", c, "a.c=2", c, "a.b=5"]) == {
            "c": {"a.b": "5", "a.c": "2"}
        }

    @pytest.mark.parametrize(
        "args",
        [
            [_NAMES.c, "a.b=1", _NAMES.config_env, "a.b=ENV"],
            [_NAMES.config_env, "a.b=ENV", _NAMES.c, "a.b=1"],
        ],
    )
    def test_c_and_config_env_are_kept_apart(self, args: list[str]):
        assert parse_git_main_read_opts(args) == {
            "c": {"a.b": "1"},
            "config_env": {"a.b": "ENV"},
        }

    def test_every_cap_c_is_kept_in_order_an_empty_one_too(self):
        cap_c = _NAMES.C
        assert parse_git_main_read_opts([cap_c, "a", cap_c, "", cap_c, "b"]) == {
            "C": [Path("a"), Path(""), Path("b")]
        }

    def test_a_cap_c_that_is_another_options_value_isnt_a_directory(self):
        assert parse_git_main_read_opts([_NAMES.namespace, "-C", "-C", "x"]) == {
            "namespace": "-C",
            "C": [Path("x")],
        }

    @pytest.mark.parametrize(
        "args",
        [
            [_ALIASES["paginate"], _ALIASES["no_pager"]],
            [_ALIASES["no_pager"], _ALIASES["paginate"]],
            [_NAMES.no_pager, _NAMES.paginate, _NAMES.no_pager],
        ],
    )
    def test_paginate_and_no_pager_are_both_kept(self, args: list[str]):
        assert parse_git_main_read_opts(args) == {"paginate": True, "no_pager": True}

    def test_literal_and_no_literal_pathspecs_are_both_kept(self):
        assert parse_git_main_read_opts(
            [_NAMES.literal_pathspecs, _NAMES.no_literal_pathspecs]
        ) == {"literal_pathspecs": True, "no_literal_pathspecs": True}

    @pytest.mark.parametrize(
        "stop, field, value",
        [
            (f"{_NAMES.list_cmds}=main", "list_cmds", ["main"]),
            (_NAMES.help, "help", True),
            (_NAMES.version, "version", True),
            (_NAMES.exec_path, "get_exec_path", True),
        ],
    )
    def test_options_after_one_on_which_git_stops_are_read_too(
        self, stop: str, field: str, value: Any
    ):
        cap_c = _NAMES.C
        assert parse_git_main_read_opts([cap_c, "a", stop, cap_c, "b"]) == {
            "C": [Path("a"), Path("b")],
            field: value,
        }

    def test_an_empty_list_cmds_is_one_empty_group(self):
        assert parse_git_main_read_opts([f"{_NAMES.list_cmds}="]) == {"list_cmds": [""]}

    def test_the_options_come_one_by_one_in_their_order(self):
        assert read_git_main_read_opts(
            [_ALIASES["no_pager"], _NAMES.C, "a", _ALIASES["paginate"]]
        ) == [{"no_pager": True}, {"C": [Path("a")]}, {"paginate": True}]


class TestRefusing:
    def test_message_names_the_value_and_the_reason(self):
        with pytest.raises(GitUnreadablePropsException) as e:
            parse_git_main_read_opts(["--frobnicate"])
        assert (
            str(e.value)
            == "Can't read '--frobnicate' back into props: git has no such main option."
        )

    @pytest.mark.parametrize(
        "args, value, reason",
        [
            (["--frobnicate"], "--frobnicate", "git has no such main option"),
            ([f"{_NAMES.bare}=yes"], "--bare=yes", "git has no such main option"),
            (
                [f"{_NAMES.list_cmds}=main", "--frobnicate"],
                "--frobnicate",
                "git has no such main option",
            ),
            ([_NAMES.list_cmds], "--list-cmds", "it takes its value after ="),
            ([_NAMES.c], "-c", "it takes a value, and none is given"),
            (
                [_NAMES.no_pager, _NAMES.C],
                "-C",
                "it takes a value, and none is given",
            ),
            (
                ["status"],
                "status",
                "git takes it for the subcommand, not for a main option",
            ),
            (
                [_NAMES.config_env, "a.b"],
                "a.b",
                "git needs <name>=<envvar>, with an env var name",
            ),
            (
                [f"{_NAMES.config_env}=a.b="],
                "a.b=",
                "git needs <name>=<envvar>, with an env var name",
            ),
        ],
    )
    def test_refuses_what_cant_be_read(self, args: list[str], value: str, reason: str):
        with pytest.raises(GitUnreadablePropsException) as e:
            parse_git_main_read_opts(args)
        assert (e.value.value, e.value.reason) == (value, reason)


class TestReadingWhatGitboltGives:
    """
    What gitbolt puts on the command line reads back to the options it was given.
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
        assert parse_git_main_read_opts(git.build_main_cmd_args()) == {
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
        assert parse_git_main_read_opts(git.build_main_cmd_args()) == {}

    @pytest.mark.parametrize("prefer_cli", [True, False])
    def test_an_override_cant_remove_a_raw_option(self, prefer_cli: bool):
        git = CLISimpleGitCommand(
            opts=[_NAMES.c, "a.b=1", _NAMES.bare], prefer_cli=prefer_cli
        ).git_opts_override(c={"a.b": UNSET}, bare=False)
        assert parse_git_main_read_opts(git.build_main_cmd_args()) == {
            "c": {"a.b": "1"},
            "bare": True,
        }

    @pytest.mark.parametrize(
        "prefer_cli, in_order",
        [
            (True, [{"paginate": True}, {"no_pager": True}]),
            (False, [{"no_pager": True}, {"paginate": True}]),
        ],
    )
    def test_both_sides_of_paginate_and_no_pager_are_kept_the_preferred_one_last(
        self, prefer_cli: bool, in_order: list[dict[str, Any]]
    ):
        git = CLISimpleGitCommand(
            opts=[_ALIASES["no_pager"]], prefer_cli=prefer_cli
        ).git_opts_override(paginate=True)
        args = git.build_main_cmd_args()
        assert parse_git_main_read_opts(args) == {"paginate": True, "no_pager": True}
        assert read_git_main_read_opts(args) == in_order

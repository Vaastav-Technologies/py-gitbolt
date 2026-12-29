#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the models of ``gitbolt.models``.
"""

import threading
from dataclasses import fields
from pathlib import Path
from typing import Any, get_type_hints

import pytest
from vt.utils.commons.commons.core_py import UNSET

from gitbolt import GitProps
from gitbolt.models import (
    GIT_ENV_VAR_NAMES,
    GIT_READ_OPT_NAMES,
    GitEnvVars,
    GitOpts,
    GitReadOpts,
)
from gitbolt.subprocess.utils.main_cmd import (
    parse_git_main_read_opts,
    read_git_main_read_opts,
)

_REPO = Path("repo")


def _props_of(args: list[str], envs: GitEnvVars | None = None) -> GitProps:
    """
    Make the props of a git given the main options ``args`` and the env vars ``envs``, starting in ``repo``.
    """
    return GitProps(
        parse_git_main_read_opts(args),
        {} if envs is None else envs,
        _REPO,
        read_git_main_read_opts(args),
    )


class TestTheNamesOfTheKeysAreExactlyTheKeys:
    @pytest.mark.parametrize(
        "names, typed_dict",
        [(GIT_READ_OPT_NAMES, GitReadOpts), (GIT_ENV_VAR_NAMES, GitEnvVars)],
    )
    def test_the_fields_are_the_keys_of_the_typed_dict(self, names, typed_dict):
        assert [field.name for field in fields(names)] == list(
            get_type_hints(typed_dict)
        )

    @pytest.mark.parametrize("names", [GIT_READ_OPT_NAMES, GIT_ENV_VAR_NAMES])
    def test_each_name_is_the_name_of_its_field(self, names):
        assert all(getattr(names, field.name) == field.name for field in fields(names))

    def test_a_name_is_its_literal_key(self):
        assert GIT_READ_OPT_NAMES.glob_pathspecs == "glob_pathspecs"
        assert GIT_ENV_VAR_NAMES.GIT_DIR == "GIT_DIR"


class TestGitPropsCopies:
    def test_changing_the_given_opts_changes_nothing(self):
        opts: GitOpts = {"c": {"user.name": "Alice"}, "C": [Path("a")]}
        props = GitProps(opts, {}, Path("repo"), [])
        opts["c"]["user.name"] = "Bob"
        opts["C"].append(Path("b"))  # type: ignore[attr-defined] - the test gives a list
        assert props.opts == {"c": {"user.name": "Alice"}, "C": [Path("a")]}

    def test_changing_the_given_envs_changes_nothing(self):
        envs: GitEnvVars = {"GIT_AUTHOR_NAME": "Alice"}
        props = GitProps({}, envs, Path("repo"), [])
        envs["GIT_AUTHOR_NAME"] = "Bob"
        assert props.envs == {"GIT_AUTHOR_NAME": "Alice"}

    def test_changing_the_returned_opts_changes_nothing(self):
        props = GitProps(
            {"c": {"user.name": "Alice"}, "C": [Path("a")]}, {}, Path("repo"), []
        )
        returned = props.opts
        returned["c"]["user.name"] = "Bob"
        returned["C"].append(Path("b"))  # type: ignore[attr-defined] - the props give a list
        assert props.opts == {"c": {"user.name": "Alice"}, "C": [Path("a")]}
        assert props.effective_dir == Path("repo", "a")

    def test_changing_the_returned_envs_changes_nothing(self):
        props = GitProps({}, {"GIT_AUTHOR_NAME": "Alice"}, Path("repo"), [])
        props.envs["GIT_AUTHOR_NAME"] = "Bob"
        assert props.envs == {"GIT_AUTHOR_NAME": "Alice"}

    def test_each_read_is_equal_but_a_new_copy(self):
        props = GitProps({"no_pager": True}, {"GIT_TRACE": True}, Path("repo"), [])
        assert props.opts == props.opts and props.opts is not props.opts
        assert props.envs == props.envs and props.envs is not props.envs


class TestGitPropsLeavesOutWhatIsNotSet:
    @pytest.mark.parametrize("value", [None, UNSET])
    def test_opts(self, value: Any):
        assert GitProps(
            {"bare": value, "no_pager": True}, {}, Path("repo"), []
        ).opts == {"no_pager": True}

    @pytest.mark.parametrize("value", [None, UNSET])
    def test_envs(self, value: Any):
        assert GitProps(
            {}, {"GIT_EDITOR": value, "GIT_TRACE": False}, Path("repo"), []
        ).envs == {"GIT_TRACE": False}

    @pytest.mark.parametrize("value", [None, UNSET])
    def test_cap_c(self, value: Any):
        assert GitProps({"C": value}, {}, Path("repo"), []).effective_dir == Path(
            "repo"
        )


class TestGitPropsEffectiveDir:
    @pytest.mark.parametrize(
        "cap_c, expected",
        [
            ([], Path("repo")),
            ([Path("a")], Path("repo", "a")),
            ([Path("a"), Path("b")], Path("repo", "a", "b")),
            ([Path("a"), Path(""), Path("b")], Path("repo", "a", "b")),
            ([Path("")], Path("repo")),
            ([Path("a"), Path("..")], Path("repo", "a", "..")),
        ],
    )
    def test_each_cap_c_moves_on_from_the_one_before(
        self, cap_c: list[Path], expected: Path
    ):
        assert GitProps({"C": cap_c}, {}, Path("repo"), []).effective_dir == expected

    def test_an_absolute_cap_c_starts_again(self, tmp_path: Path):
        props = GitProps({"C": [Path("a"), tmp_path, Path("b")]}, {}, Path("repo"), [])
        assert props.effective_dir == tmp_path / "b"

    def test_a_relative_start_stays_relative(self):
        assert GitProps({"C": [Path("a")]}, {}, Path("."), []).effective_dir == Path(
            "a"
        )

    def test_env_vars_dont_move_it(self):
        props = GitProps(
            {}, {"GIT_DIR": Path("x.git"), "GIT_WORK_TREE": Path("x")}, Path("repo"), []
        )
        assert props.effective_dir == Path("repo")

    def test_is_not_checked_to_exist(self, tmp_path: Path):
        assert (
            GitProps({"C": [Path("missing")]}, {}, tmp_path, []).effective_dir
            == tmp_path / "missing"
        )

    def test_is_computed_once(self):
        """
        Each computation builds a new ``Path``, as two equal ``GitProps`` show. So reading the same object twice from
        one ``GitProps`` means it was computed once and kept.
        """
        props = GitProps({"C": [Path("a")]}, {}, Path("repo"), [])
        other = GitProps({"C": [Path("a")]}, {}, Path("repo"), [])
        assert props.effective_dir == other.effective_dir
        assert props.effective_dir is not other.effective_dir
        assert props.effective_dir is props.effective_dir

    def test_concurrent_first_reads_agree(self):
        props = GitProps({"C": [Path("a"), Path("b")]}, {}, Path("repo"), [])
        results: list[Path] = []
        threads = [
            threading.Thread(target=lambda: results.append(props.effective_dir))
            for _ in range(8)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert results == [Path("repo", "a", "b")] * 8


class TestGitPropsOptsInOrder:
    def test_gives_back_the_options_one_by_one_in_order(self):
        in_order: list[GitReadOpts] = [
            {"paginate": True},
            {"C": [Path("a")]},
            {"no_pager": True},
        ]
        props = GitProps(
            {"paginate": True, "C": [Path("a")], "no_pager": True},
            {},
            Path("repo"),
            in_order,
        )
        assert props.opts_in_order() == in_order

    def test_changing_the_given_or_returned_list_changes_nothing(self):
        in_order: list[GitReadOpts] = [{"c": {"a.b": "1"}}]
        props = GitProps({"c": {"a.b": "1"}}, {}, Path("repo"), in_order)
        in_order[0]["c"]["a.b"] = "2"
        in_order.append({"bare": True})
        returned = props.opts_in_order()
        returned[0]["c"]["a.b"] = "3"
        returned.append({"bare": True})
        assert props.opts_in_order() == [{"c": {"a.b": "1"}}]

    def test_each_call_is_equal_but_a_new_copy(self):
        props = GitProps({"bare": True}, {}, Path("repo"), [{"bare": True}])
        assert props.opts_in_order() == props.opts_in_order()
        assert props.opts_in_order() is not props.opts_in_order()

    @pytest.mark.parametrize("value", [None, UNSET])
    def test_leaves_out_what_is_not_set(self, value: Any):
        props = GitProps(
            {"bare": True}, {}, Path("repo"), [{"namespace": value}, {"bare": True}]
        )
        assert props.opts_in_order() == [{"bare": True}]


class TestGitPropsRefusesWrongTypes:
    @pytest.mark.parametrize(
        "opts, envs, start_dir, opts_in_order, message",
        [
            (
                ["--no-pager"],
                {},
                Path("repo"),
                [],
                "GitProps opts must be a dict, not list.",
            ),
            (None, {}, Path("repo"), [], "GitProps opts must be a dict, not NoneType."),
            (
                {},
                ["GIT_TRACE=1"],
                Path("repo"),
                [],
                "GitProps envs must be a dict, not list.",
            ),
            ({}, None, Path("repo"), [], "GitProps envs must be a dict, not NoneType."),
            ({}, {}, "repo", [], "GitProps start_dir must be a Path, not str."),
            ({}, {}, None, [], "GitProps start_dir must be a Path, not NoneType."),
            (
                {},
                {},
                Path("repo"),
                {"no_pager": True},
                "GitProps opts_in_order must be a list, not dict.",
            ),
            (
                {},
                {},
                Path("repo"),
                None,
                "GitProps opts_in_order must be a list, not NoneType.",
            ),
            (
                {},
                {},
                Path("repo"),
                [{"bare": True}, "--no-pager"],
                "GitProps opts_in_order[1] must be a dict, not str.",
            ),
        ],
    )
    def test_raises_type_error(
        self, opts: Any, envs: Any, start_dir: Any, opts_in_order: Any, message: str
    ):
        with pytest.raises(TypeError) as raised:
            GitProps(opts, envs, start_dir, opts_in_order)
        assert str(raised.value) == message

    def test_accepts_the_right_types(self):
        props = GitProps({}, {}, Path("repo"), [])
        assert (props.opts, props.envs, props.effective_dir) == ({}, {}, Path("repo"))


class TestGitPropsGitDir:
    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            ([], {}, None),
            ([], {"GIT_DIR": Path("a.git")}, _REPO / "a.git"),
            (["--git-dir", "b.git"], {"GIT_DIR": Path("a.git")}, _REPO / "b.git"),
            (["--git-dir=b.git", "--git-dir", "c.git"], {}, _REPO / "c.git"),
            (
                ["-C", "x", "--git-dir", "b.git", "-C", "y"],
                {},
                _REPO / "x" / "y" / "b.git",
            ),
        ],
    )
    def test_the_last_option_wins_over_the_env_var_from_effective_dir(
        self, args: list[str], envs: GitEnvVars, expected: Path | None
    ):
        assert _props_of(args, envs).git_dir == expected

    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            (["-C", "x", "--bare", "-C", "y"], {}, _REPO / "x"),
            (["--bare"], {"GIT_DIR": Path("a.git")}, _REPO / "a.git"),
            (["--git-dir", "b.git", "--bare"], {}, _REPO / "b.git"),
            (["--bare", "--git-dir", "b.git"], {}, _REPO / "b.git"),
        ],
    )
    def test_bare_sets_the_dir_git_is_in_only_if_none_is_set(
        self, args: list[str], envs: GitEnvVars, expected: Path
    ):
        assert _props_of(args, envs).git_dir == expected

    def test_an_absolute_one_stays(self, tmp_path: Path):
        assert _props_of(["-C", "x", "--git-dir", str(tmp_path)]).git_dir == tmp_path


class TestGitPropsWorkTree:
    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            ([], {}, None),
            ([], {"GIT_WORK_TREE": Path("a")}, _REPO / "a"),
            (["--work-tree", "b"], {"GIT_WORK_TREE": Path("a")}, _REPO / "b"),
            (["--work-tree=b", "--work-tree", "c"], {}, _REPO / "c"),
            (["-C", "x", "--work-tree", "b"], {}, _REPO / "x" / "b"),
        ],
    )
    def test_the_last_option_wins_over_the_env_var_from_effective_dir(
        self, args: list[str], envs: GitEnvVars, expected: Path | None
    ):
        assert _props_of(args, envs).work_tree == expected


class TestGitPropsBare:
    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            (["--bare"], {}, True),
            (["--bare", "--git-dir", "b.git"], {}, True),
            ([], {}, None),
            (["--git-dir", "b.git"], {"GIT_WORK_TREE": Path("a")}, None),
        ],
    )
    def test_only_bare_decides_it(
        self, args: list[str], envs: GitEnvVars, expected: bool | None
    ):
        assert _props_of(args, envs).bare is expected


class TestGitPropsNamespace:
    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            ([], {}, None),
            ([], {"GIT_NAMESPACE": "a"}, "a"),
            (["--namespace", "b"], {"GIT_NAMESPACE": "a"}, "b"),
            (["--namespace=b", "--namespace", "a/c"], {}, "a/c"),
        ],
    )
    def test_the_last_option_wins_over_the_env_var_as_given(
        self, args: list[str], envs: GitEnvVars, expected: str | None
    ):
        assert _props_of(args, envs).namespace == expected


class TestGitPropsShallowFile:
    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            ([], {}, None),
            ([], {"GIT_SHALLOW_FILE": Path("s")}, _REPO / "s"),
            (["--shallow-file", "t"], {"GIT_SHALLOW_FILE": Path("s")}, _REPO / "t"),
            (["--shallow-file", "t", "-C", "x"], {}, _REPO / "x" / "t"),
        ],
    )
    def test_the_option_wins_over_the_env_var_from_effective_dir(
        self, args: list[str], envs: GitEnvVars, expected: Path | None
    ):
        assert _props_of(args, envs).shallow_file == expected


class TestGitPropsPaginate:
    @pytest.mark.parametrize(
        "args, expected",
        [
            ([], None),
            (["-p"], True),
            (["--no-pager"], False),
            (["-p", "-P"], False),
            (["-P", "--paginate"], True),
            (["-P", "-C", "x", "-p", "--bare"], True),
        ],
    )
    def test_the_last_of_p_and_no_pager_wins(
        self, args: list[str], expected: bool | None
    ):
        assert _props_of(args).paginate is expected


class TestGitPropsPager:
    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            ([], {}, None),
            ([], {"GIT_PAGER": "less"}, "less"),
            (["-c", "core.pager=more"], {"GIT_PAGER": "less"}, "less"),
            (["-c", "core.pager=more"], {}, "more"),
            (["-c", "core.pager=more", "-c", "CORE.PAGER=most"], {}, "most"),
            (["-c", "core.pager="], {}, ""),
            ([], {"GIT_PAGER": "cat"}, "cat"),
            (["-c", "core.editor=vi"], {}, None),
        ],
    )
    def test_git_pager_wins_over_the_last_core_pager(
        self, args: list[str], envs: GitEnvVars, expected: str | None
    ):
        assert _props_of(args, envs).pager == expected

    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            (["--config-env", "core.pager=GIT_EDITOR"], {"GIT_EDITOR": "vi"}, "vi"),
            (["--config-env", "core.pager=MY_PAGER"], {}, None),
            (
                ["--config-env", "core.pager=GIT_EDITOR", "-c", "core.pager=more"],
                {"GIT_EDITOR": "vi"},
                "more",
            ),
            (
                ["-c", "core.pager=more", "--config-env", "core.pager=GIT_EDITOR"],
                {"GIT_EDITOR": "vi"},
                "vi",
            ),
        ],
    )
    def test_config_env_takes_the_value_of_an_env_var_the_props_hold(
        self, args: list[str], envs: GitEnvVars, expected: str | None
    ):
        assert _props_of(args, envs).pager == expected

    def test_a_core_pager_without_a_value_isnt_a_pager(self):
        """
        ``-c core.pager`` alone is ``True``, which git refuses for a command.
        """
        assert _props_of(["-c", "core.pager=more", "-c", "core.pager"]).pager is None


class TestGitPropsPathspecs:
    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            ([], {}, None),
            ([], {"GIT_LITERAL_PATHSPECS": 1}, True),
            ([], {"GIT_LITERAL_PATHSPECS": 0}, False),
            ([], {"GIT_LITERAL_PATHSPECS": False}, False),
            (["--literal-pathspecs"], {"GIT_LITERAL_PATHSPECS": 0}, True),
            (["--no-literal-pathspecs"], {"GIT_LITERAL_PATHSPECS": 1}, False),
            (["--no-literal-pathspecs", "--literal-pathspecs"], {}, True),
            (["--literal-pathspecs", "--no-literal-pathspecs"], {}, False),
        ],
    )
    def test_literal_is_the_last_option_or_the_env_var(
        self, args: list[str], envs: GitEnvVars, expected: bool | None
    ):
        assert _props_of(args, envs).literal_pathspecs is expected

    @pytest.mark.parametrize(
        "prop, flag, env",
        [
            ("glob_pathspecs", "--glob-pathspecs", "GIT_GLOB_PATHSPECS"),
            ("noglob_pathspecs", "--noglob-pathspecs", "GIT_NOGLOB_PATHSPECS"),
            ("icase_pathspecs", "--icase-pathspecs", "GIT_ICASE_PATHSPECS"),
        ],
    )
    @pytest.mark.parametrize(
        "given_flag, env_value, expected",
        [
            (False, None, None),
            (False, 1, True),
            (False, 0, False),
            (False, True, True),
            (True, None, True),
            (True, 0, True),
        ],
    )
    def test_each_other_is_its_option_or_else_its_env_var(
        self,
        prop: str,
        flag: str,
        env: str,
        given_flag: bool,
        env_value: Any,
        expected: bool | None,
    ):
        envs: Any = {} if env_value is None else {env: env_value}
        props = _props_of([flag] if given_flag else [], envs)
        assert getattr(props, prop) is expected

    def test_combinations_git_refuses_are_reported_as_given(self):
        props = _props_of(["--glob-pathspecs", "--noglob-pathspecs"])
        assert (props.glob_pathspecs, props.noglob_pathspecs) == (True, True)


class TestGitPropsReplaceObjects:
    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            ([], {}, None),
            (["--no-replace-objects"], {}, False),
            ([], {"GIT_NO_REPLACE_OBJECTS": 1}, False),
            ([], {"GIT_NO_REPLACE_OBJECTS": True}, False),
            ([], {"GIT_NO_REPLACE_OBJECTS": False}, False),
        ],
    )
    def test_the_option_or_the_env_var_with_any_value_turns_them_off(
        self, args: list[str], envs: GitEnvVars, expected: bool | None
    ):
        assert _props_of(args, envs).replace_objects is expected


class TestGitPropsSwitchesTurnedOffByAnOption:
    @pytest.mark.parametrize(
        "prop, flag, env, env_value, expected",
        [
            ("lazy_fetch", None, "GIT_NO_LAZY_FETCH", None, None),
            ("lazy_fetch", None, "GIT_NO_LAZY_FETCH", 1, False),
            ("lazy_fetch", None, "GIT_NO_LAZY_FETCH", 0, True),
            ("lazy_fetch", "--no-lazy-fetch", "GIT_NO_LAZY_FETCH", 0, False),
            ("optional_locks", None, "GIT_OPTIONAL_LOCKS", None, None),
            ("optional_locks", None, "GIT_OPTIONAL_LOCKS", 0, False),
            ("optional_locks", None, "GIT_OPTIONAL_LOCKS", True, True),
            ("optional_locks", "--no-optional-locks", "GIT_OPTIONAL_LOCKS", 1, False),
            ("advice", None, "GIT_ADVICE", None, None),
            ("advice", None, "GIT_ADVICE", 0, False),
            ("advice", None, "GIT_ADVICE", True, True),
            ("advice", "--no-advice", "GIT_ADVICE", True, False),
        ],
    )
    def test_the_option_turns_it_off_or_else_the_env_var_decides(
        self,
        prop: str,
        flag: str | None,
        env: str,
        env_value: Any,
        expected: bool | None,
    ):
        envs: Any = {} if env_value is None else {env: env_value}
        props = _props_of([] if flag is None else [flag], envs)
        assert getattr(props, prop) is expected


class TestGitPropsExecPath:
    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            ([], {}, None),
            ([], {"GIT_EXEC_PATH": Path("a")}, _REPO / "a"),
            (["--exec-path=b"], {"GIT_EXEC_PATH": Path("a")}, _REPO / "b"),
            (["--exec-path=b", "--exec-path=c"], {}, _REPO / "c"),
            (["-C", "x", "--exec-path=b"], {}, _REPO / "x" / "b"),
        ],
    )
    def test_the_last_option_wins_over_the_env_var_from_effective_dir(
        self, args: list[str], envs: GitEnvVars, expected: Path | None
    ):
        assert _props_of(args, envs).exec_path == expected

    def test_a_bare_exec_path_sets_no_directory(self):
        assert _props_of(["--exec-path"]).exec_path is None


class TestGitPropsAttrSource:
    @pytest.mark.parametrize(
        "args, envs, expected",
        [
            ([], {}, None),
            ([], {"GIT_ATTR_SOURCE": "HEAD"}, "HEAD"),
            (["--attr-source", "main"], {"GIT_ATTR_SOURCE": "HEAD"}, "main"),
            (["--attr-source=main", "--attr-source", "v1"], {}, "v1"),
        ],
    )
    def test_the_last_option_wins_over_the_env_var_as_given(
        self, args: list[str], envs: GitEnvVars, expected: str | None
    ):
        assert _props_of(args, envs).attr_source == expected

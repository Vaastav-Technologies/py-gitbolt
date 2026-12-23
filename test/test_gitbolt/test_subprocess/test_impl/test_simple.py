#!/usr/bin/env python3
# coding=utf-8

"""
Tests for Git command interfaces with default implementation using subprocess calls.
"""
import copy
import hashlib
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from vt.utils.commons.commons.core_py import UNSET
from vt.utils.errors.error_specs import ERR_DATA_FORMAT_ERR, ERR_INVALID_USAGE

import gitbolt
from gitbolt.exceptions import GitExitingException
from gitbolt.subprocess.exceptions import GitCmdException
from gitbolt.subprocess.base import GitSession
from gitbolt.hash_object import UtilHashObjectArgsValidator
from gitbolt.config import UtilConfigArgsValidator
from gitbolt.subprocess.hash_object import IndividuallyOverridableHOCAB
from gitbolt.subprocess.config import IndividuallyOverridableCCAB
from gitbolt.subprocess.config_util import config_stdout
from gitbolt.subprocess.impl.simple import (
    SimpleGitCommand,
    CLISimpleGitCommand,
    HashObjectCommandImpl,
    WritingHashObjectCommandImpl,
    ConfigCommandImpl,
)
from gitbolt.subprocess.utils.session import cat_file_data, cat_file_tree_data, cat_file_commit_content


def test_exec_path():
    git = SimpleGitCommand()
    assert isinstance(git.exec_path(), Path)


def test_exec_path_override_still_runs_commands():
    """
    An ``exec_path`` override is passed as ``--exec-path=<path>``: a bare ``--exec-path`` would make git print the path
    and exit, so no command would run (#21).
    """
    git = SimpleGitCommand()
    exec_path = git.exec_path()
    overridden = git.git_opts_override(exec_path=exec_path)
    assert overridden.exec_path() == exec_path
    assert overridden.version().version() == git.version().version()


def _git_state(git: SimpleGitCommand) -> dict[str, object]:
    """
    Snapshot everything a ``Git`` holds or builds, as deep copies, so a later snapshot can be compared with it.
    """
    state: dict[str, object] = {
        "main_cmd_opts": copy.deepcopy(git._main_cmd_opts),
        "env_vars": copy.deepcopy(git._env_vars),
        "main_cmd_args": git.build_main_cmd_args(),
        "git_envs": git.build_git_envs(),
        "str": str(git),
    }
    if isinstance(git, CLISimpleGitCommand):
        state["cli_opts"] = copy.deepcopy(git._main_cmd_cli_opts)
        state["cli_envs"] = copy.deepcopy(git._cmd_cli_envs)
        state["prefer_cli"] = git.prefer_cli
    return state


class TestExecPathChangesNothing:
    """
    Reading ``exec_path()`` asks git with a bare ``--exec-path`` added to the built main options. That option must go only
    to the run: neither the ``Git``, nor the options and envs it was given, may keep it.
    """

    @pytest.mark.parametrize(
        "git",
        [
            SimpleGitCommand(),
            SimpleGitCommand().git_opts_override(no_advice=True, c={"core.quotepath": "false"}),
            SimpleGitCommand().git_envs_override(GIT_TRACE=False),
            CLISimpleGitCommand(),
            CLISimpleGitCommand(opts=["--no-pager", "-c", "core.quotepath=false"], envs={"GIT_TRACE": "0"}),
            CLISimpleGitCommand(opts=["--no-pager"], prefer_cli=True).git_opts_override(no_advice=True),
            CLISimpleGitCommand(opts=["--no-pager"], prefer_cli=False).git_opts_override(no_advice=True),
        ],
    )
    def test_git_unchanged(self, git):
        before = _git_state(git)
        git.exec_path()
        git.exec_path()
        assert _git_state(git) == before

    @pytest.mark.parametrize("prefer_cli", [True, False])
    def test_given_cli_opts_and_envs_unchanged(self, prefer_cli):
        opts = ["--no-pager", "-c", "core.quotepath=false"]
        envs = {"GIT_TRACE": "0"}
        git = CLISimpleGitCommand(opts=opts, envs=envs, prefer_cli=prefer_cli)
        git.exec_path()
        assert opts == ["--no-pager", "-c", "core.quotepath=false"]
        assert envs == {"GIT_TRACE": "0"}

    def test_exec_path_override_unchanged(self):
        git = SimpleGitCommand()
        exec_path = git.exec_path()
        overridden = git.git_opts_override(exec_path=exec_path)
        before = _git_state(overridden)
        assert overridden.exec_path() == exec_path
        assert _git_state(overridden) == before
        assert overridden.build_main_cmd_args() == [f"--exec-path={exec_path}"]

    def test_clones_unchanged(self):
        git = CLISimpleGitCommand(opts=["--no-pager"])
        clone = git.git_opts_override(no_advice=True)
        git_before, clone_before = _git_state(git), _git_state(clone)
        clone.exec_path()
        git.exec_path()
        assert _git_state(git) == git_before
        assert _git_state(clone) == clone_before

    def test_commands_still_run_after(self):
        git = SimpleGitCommand().git_opts_override(no_advice=True)
        version = git.version().version()
        git.exec_path()
        assert git.version().version() == version


def test_preserve_main_cmd_opt_order_in_single_override():
    exec_path = Path("some/path")
    c_paths = [Path("path"), Path("to/repo")]
    git = SimpleGitCommand().git_opts_override(exec_path=exec_path, C=c_paths)
    assert git.build_main_cmd_args() == [
        f"--exec-path={exec_path}",
        "-C",
        str(c_paths[0]),
        "-C",
        str(c_paths[1]),
    ]


def test_overrides_and_exec_path():
    git = SimpleGitCommand()
    assert git.git_opts_override(exec_path=None).exec_path() is not None


@pytest.mark.parametrize("git", [SimpleGitCommand(), CLISimpleGitCommand()])
class TestMainGit:
    class TestMainCmdOverrides:
        class TestSupplied:
            class TestSameCall:
                def test_one_supplied(self, git):
                    assert ["--no-replace-objects"] == git.git_opts_override(
                        no_replace_objects=True
                    ).build_main_cmd_args()

                def test_multiple_supplied(self, git):
                    assert git.git_opts_override(
                        no_replace_objects=True, git_dir=Path(), paginate=True
                    ).build_main_cmd_args() == [
                        "--no-replace-objects",
                        "--git-dir",
                        ".",
                        "--paginate",
                    ]

        class TestMultipleCalls:
            def test_one_supplied(self, git):
                assert git.git_opts_override().git_opts_override(
                    exec_path=Path("tmp")
                ).git_opts_override(noglob_pathspecs=True).build_main_cmd_args() == [
                    "--exec-path=tmp",
                    "--noglob-pathspecs",
                ]

            def test_multiple_supplied(self, git):
                assert git.git_opts_override(exec_path=Path("tmp")).git_opts_override(
                    noglob_pathspecs=True, no_advice=True
                ).git_opts_override(
                    config_env={"auth": "suhas", "comm": "suyog"}
                ).build_main_cmd_args() == [
                    "--exec-path=tmp",
                    "--noglob-pathspecs",
                    "--no-advice",
                    "--config-env",
                    "auth=suhas",
                    "--config-env",
                    "comm=suyog",
                ]

        class TestOverrideValues:
            def test_unset_value_alone(self, git):
                """
                only --exec-path is set in first ``git_opts_override()`` call and is unset in next ``git_opts_override()`` call.
                """
                assert (
                    git.git_opts_override(exec_path=Path("tmp"))
                    .git_opts_override(exec_path=UNSET)
                    .build_main_cmd_args()
                    == []
                )

            def test_unset_value_defined_with_others(self, git):
                """
                -C and --exec-path is set in first ``git_opts_override()`` call and is unset in next ``git_opts_override()`` call.
                """
                assert git.git_opts_override(
                    exec_path=Path("tmp"), C=[Path()]
                ).git_opts_override(exec_path=UNSET).build_main_cmd_args() == [
                    "-C",
                    ".",
                ]

            class TestMultipleCalls:
                def test_unset_value_on_last_call(self, git):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in last ``git_opts_override()`` call.
                    """
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                    ]

                def test_unset_value_on_non_last_call(self, git):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * --no-replace-objects is set in last ``git_opts_override()`` call.
                    """
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).git_opts_override(
                        no_replace_objects=True
                    ).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                        "--no-replace-objects",
                    ]

                def test_no_value_on_non_last_call(self, git):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * no value given to last ``git_opts_override()`` call.
                    """
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(
                        exec_path=UNSET
                    ).git_opts_override().build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                    ]

                def test_re_set_value_on_non_last_call(self, git):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * --no-replace-objects is set in last ``git_opts_override()`` call.
                    """
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).git_opts_override(
                        exec_path=Path()
                    ).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                        "--exec-path=.",
                    ]

        class TestIndividualMethods:
            class TestSmallC:
                @pytest.mark.parametrize(
                    "input_dict,expected",
                    [
                        # Simple key-value
                        ({"foo.bar": "baz"}, ["-c", "foo.bar=baz"]),
                        # Empty string value
                        ({"foo.bar": ""}, ["-c", "foo.bar="]),
                        # Boolean True (no equals sign)
                        ({"foo.bar": True}, ["-c", "foo.bar"]),
                        # Boolean False (explicit empty string)
                        ({"foo.bar": False}, ["-c", "foo.bar="]),
                        # None (treated as True)
                        ({"foo.bar": None}, ["-c", "foo.bar"]),
                        # Mixed values
                        (
                            {
                                "a.b": "x",
                                "c.d": "",
                                "e.f": True,
                                "g.h": False,
                                "i.j": None,
                            },
                            [
                                "-c",
                                "a.b=x",
                                "-c",
                                "c.d=",
                                "-c",
                                "e.f",
                                "-c",
                                "g.h=",
                                "-c",
                                "i.j",
                            ],
                        ),
                        # Empty config (no args)
                        ({}, []),
                        # c is None
                        (None, []),
                        # c is UNSET
                        (UNSET, []),
                        # Missing key
                        ({}, []),
                        # UNSET should remove the key
                        (
                            {"foo.bar": "value", "bar.baz": UNSET},
                            ["-c", "foo.bar=value"],
                        ),
                        # All keys are unset
                        ({"foo.bar": UNSET}, []),
                        # Mixed unset, true, false
                        (
                            {"a.b": UNSET, "b.c": True, "c.d": False},
                            ["-c", "b.c", "-c", "c.d="],
                        ),
                    ],
                )
                def test_main_cmd_c_args(self, git, input_dict, expected):
                    git = git.git_opts_override(c=input_dict)
                    assert git._main_cmd_small_c_args() == expected

    class TestEnvOverrides:
        class TestSupplied:
            class TestSameCall:
                def test_one_supplied(self, git):
                    assert git.git_envs_override(GIT_TRACE=True).build_git_envs() == {
                        "GIT_TRACE": "True"
                    }

                def test_multiple_supplied(self, git):
                    assert git.git_envs_override(
                        GIT_TRACE=1, GIT_DIR=Path("/tmp/git-dir/"), GIT_EDITOR="vim"
                    ).build_git_envs() == {
                        "GIT_TRACE": "1",
                        "GIT_DIR": str(Path("/tmp/git-dir")),
                        "GIT_EDITOR": "vim",
                    }

                class TestMainOptMixed:
                    def test_one_supplied_main_opts_last_call(self, git):
                        assert git.git_envs_override(GIT_TRACE=True).git_opts_override(
                            no_pager=True
                        ).build_git_envs() == {"GIT_TRACE": "True"}

                    def test_one_supplied_main_opts_non_last_call(self, git):
                        assert git.git_opts_override(no_pager=True).git_envs_override(
                            GIT_TRACE=True
                        ).build_git_envs() == {"GIT_TRACE": "True"}

                    def test_multiple_supplied_main_opts_first(self, git):
                        assert git.git_opts_override(no_advice=True).git_envs_override(
                            GIT_TRACE=1, GIT_DIR=Path("/tmp/git-dir/"), GIT_EDITOR="vim"
                        ).build_git_envs() == {
                            "GIT_TRACE": "1",
                            "GIT_DIR": str(Path("/tmp/git-dir")),
                            "GIT_EDITOR": "vim",
                        }

                    def test_multiple_supplied_main_opts_last(self, git):
                        assert git.git_envs_override(
                            GIT_TRACE=1, GIT_DIR=Path("/tmp/git-dir/"), GIT_EDITOR="vim"
                        ).git_opts_override(no_advice=True).build_git_envs() == {
                            "GIT_TRACE": "1",
                            "GIT_DIR": str(Path("/tmp/git-dir")),
                            "GIT_EDITOR": "vim",
                        }

        class TestMultipleCalls:
            def test_one_supplied(self, git):
                assert git.git_envs_override().git_envs_override(
                    GIT_TRACE_SETUP=2
                ).git_envs_override().build_git_envs() == {"GIT_TRACE_SETUP": "2"}

            def test_one_supplied_more_calls(self, git):
                assert git.git_envs_override().git_envs_override(
                    GIT_TRACE_SETUP=2
                ).git_envs_override(GIT_ADVICE=False).build_git_envs() == {
                    "GIT_TRACE_SETUP": "2",
                    "GIT_ADVICE": "False",
                }

            def test_multiple_supplied(self, git):
                assert git.git_envs_override(
                    GIT_SSH=Path("/tmp/SSH")
                ).git_envs_override(
                    GIT_TERMINAL_PROMPT=1, GIT_NO_REPLACE_OBJECTS=True
                ).git_envs_override(
                    GIT_ALTERNATE_OBJECT_DIRECTORIES=Path("/tmp/alter")
                ).build_git_envs() == {
                    "GIT_SSH": str(Path("/tmp/SSH")),
                    "GIT_TERMINAL_PROMPT": "1",
                    "GIT_NO_REPLACE_OBJECTS": "True",
                    "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(Path("/tmp/alter")),
                }

            class TestMainOptsMixed:
                def test_one_supplied(self, git):
                    assert (
                        git.git_envs_override()
                        .git_opts_override()
                        .git_envs_override(GIT_TRACE_SETUP=2)
                        .git_envs_override()
                        .git_opts_override(noglob_pathspecs=True, icase_pathspecs=False)
                        .build_git_envs()
                        == {"GIT_TRACE_SETUP": "2"}
                    )

                def test_one_supplied_more_calls(self, git):
                    assert git.git_envs_override().git_opts_override(
                        exec_path=Path("/tmp/git-dir")
                    ).git_envs_override(GIT_TRACE_SETUP=2).git_envs_override(
                        GIT_ADVICE=False
                    ).git_opts_override(
                        noglob_pathspecs=True, icase_pathspecs=False
                    ).build_git_envs() == {
                        "GIT_TRACE_SETUP": "2",
                        "GIT_ADVICE": "False",
                    }

                def test_multiple_supplied(self, git):
                    assert git.git_envs_override(
                        GIT_SSH=Path("/tmp/SSH")
                    ).git_opts_override(
                        exec_path=Path("/tmp/git-dir")
                    ).git_envs_override(
                        GIT_TERMINAL_PROMPT=1, GIT_NO_REPLACE_OBJECTS=True
                    ).git_envs_override(
                        GIT_ALTERNATE_OBJECT_DIRECTORIES=Path("/tmp/alter")
                    ).build_git_envs() == {
                        "GIT_SSH": str(Path("/tmp/SSH")),
                        "GIT_TERMINAL_PROMPT": "1",
                        "GIT_NO_REPLACE_OBJECTS": "True",
                        "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(Path("/tmp/alter")),
                    }

        class TestOverrideValues:
            def test_unset_value_alone(self, git):
                """
                only GIT_DIR is set in first ``git_envs_override()`` call and is unset in next ``git_envs_override()`` call.
                """
                assert (
                    git.git_envs_override(GIT_DIR=Path("tmp"))
                    .git_envs_override(GIT_DIR=UNSET)
                    .build_git_envs()
                    == {}
                )

            def test_unset_value_defined_with_others(self, git):
                """
                GIT_DIR and GIT_ADVICE is set in first ``git_envs_override()`` call and is unset in next ``git_envs_override()`` call.
                """
                assert git.git_envs_override(
                    GIT_DIR=Path("tmp"), GIT_TRACE=2, GIT_ADVICE=0
                ).git_envs_override(GIT_DIR=UNSET).build_git_envs() == {
                    "GIT_TRACE": "2",
                    "GIT_ADVICE": "0",
                }

            class TestMultipleCalls:
                def test_unset_value_on_last_call(self, git):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in last ``git_opts_override()`` call.
                    """
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                    ]

                def test_unset_value_on_non_last_call(self, git):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * --no-replace-objects is set in last ``git_opts_override()`` call.
                    """
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).git_opts_override(
                        no_replace_objects=True
                    ).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                        "--no-replace-objects",
                    ]

                def test_no_value_on_non_last_call(self, git):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * no value given to last ``git_opts_override()`` call.
                    """
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(
                        exec_path=UNSET
                    ).git_opts_override().build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                    ]

                def test_re_set_value_on_non_last_call(self, git):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * --no-replace-objects is set in last ``git_opts_override()`` call.
                    """
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).git_opts_override(
                        exec_path=Path()
                    ).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                        "--exec-path=.",
                    ]

        class TestIndividualMethods:
            class TestSmallC:
                @pytest.mark.parametrize(
                    "input_dict,expected",
                    [
                        # Simple key-value
                        ({"foo.bar": "baz"}, ["-c", "foo.bar=baz"]),
                        # Empty string value
                        ({"foo.bar": ""}, ["-c", "foo.bar="]),
                        # Boolean True (no equals sign)
                        ({"foo.bar": True}, ["-c", "foo.bar"]),
                        # Boolean False (explicit empty string)
                        ({"foo.bar": False}, ["-c", "foo.bar="]),
                        # None (treated as True)
                        ({"foo.bar": None}, ["-c", "foo.bar"]),
                        # Mixed values
                        (
                            {
                                "a.b": "x",
                                "c.d": "",
                                "e.f": True,
                                "g.h": False,
                                "i.j": None,
                            },
                            [
                                "-c",
                                "a.b=x",
                                "-c",
                                "c.d=",
                                "-c",
                                "e.f",
                                "-c",
                                "g.h=",
                                "-c",
                                "i.j",
                            ],
                        ),
                        # Empty config (no args)
                        ({}, []),
                        # c is None
                        (None, []),
                        # c is UNSET
                        (UNSET, []),
                        # Missing key
                        ({}, []),
                        # UNSET should remove the key
                        (
                            {"foo.bar": "value", "bar.baz": UNSET},
                            ["-c", "foo.bar=value"],
                        ),
                        # All keys are unset
                        ({"foo.bar": UNSET}, []),
                        # Mixed unset, true, false
                        (
                            {"a.b": UNSET, "b.c": True, "c.d": False},
                            ["-c", "b.c", "-c", "c.d="],
                        ),
                    ],
                )
                def test_main_cmd_c_args(self, git, input_dict, expected):
                    git = git.git_opts_override(c=input_dict)
                    assert git._main_cmd_small_c_args() == expected

    class TestOptsEnvMixedOverrides:
        class TestNoOverrides:
            def test_leaves_envs_empty(self, git):
                assert git._env_vars is None

            def test_leaves_opts_empty(self, git):
                assert git._main_cmd_opts == {}

        class TestOverridingPropDoesNotAffectParentProps:
            """
            Overriding properties using *_override() methods do not change the properties of the objects which they've
            overridden, instead a new object with the overridden properties is returned.
            """

            class TestEnvs:
                def test_once(self, git):
                    envs_o_git = git.git_envs_override(
                        GIT_AUTHOR_NAME="ss", GIT_OBJECT_DIRECTORY=Path("/tmp/obj-dir/")
                    )
                    assert (
                        git._env_vars is None
                    )  # parent ``git`` object protected properties still empty.
                    assert envs_o_git._env_vars == {
                        "GIT_AUTHOR_NAME": "ss",
                        "GIT_OBJECT_DIRECTORY": Path("/tmp/obj-dir/"),
                    }

                def test_twice(self, git):
                    envs_o_git = git.git_envs_override(
                        GIT_AUTHOR_NAME="ss", GIT_OBJECT_DIRECTORY=Path("/tmp/obj-dir/")
                    )
                    envs_o_o_git = envs_o_git.git_envs_override(GIT_SSH_COMMAND="gpg")
                    assert (
                        git._env_vars is None
                    )  # ancestor ``git`` object protected properties still empty.
                    assert envs_o_git._env_vars == {
                        "GIT_AUTHOR_NAME": "ss",
                        "GIT_OBJECT_DIRECTORY": Path("/tmp/obj-dir/"),
                    }  # parent git protected properties still not overridden
                    assert envs_o_o_git._env_vars == {
                        "GIT_AUTHOR_NAME": "ss",
                        "GIT_OBJECT_DIRECTORY": Path("/tmp/obj-dir/"),
                        "GIT_SSH_COMMAND": "gpg",
                    }  # new property added in child object

            class TestOpts:
                def test_once(self, git):
                    main_o_git = git.git_opts_override(
                        namespace="ss", git_dir=Path("/tmp/git-dir/.git")
                    )
                    assert (
                        git._main_cmd_opts == {}
                    )  # parent ``git`` object protected properties still empty.
                    assert main_o_git._main_cmd_opts == {
                        "namespace": "ss",
                        "git_dir": Path("/tmp/git-dir/.git"),
                    }

                def test_twice(self, git):
                    main_o_git = git.git_opts_override(
                        namespace="ss", git_dir=Path("/tmp/git-dir/.git")
                    )
                    main_o_o_git = main_o_git.git_opts_override(paginate=True)
                    assert (
                        git._main_cmd_opts == {}
                    )  # ancestor ``git`` object protected properties still empty.
                    assert main_o_git._main_cmd_opts == {
                        "namespace": "ss",
                        "git_dir": Path("/tmp/git-dir/.git"),
                    }  # parent git protected properties still not overridden
                    assert main_o_o_git._main_cmd_opts == {
                        "namespace": "ss",
                        "git_dir": Path("/tmp/git-dir/.git"),
                        "paginate": True,
                    }  # new property added in child object

        class TestOverridingOneDoesNotAffectOther:
            def test_override_envs(self, git):
                envs_o_git = git.git_envs_override(
                    GIT_AUTHOR_NAME="ss", GIT_OBJECT_DIRECTORY=Path("/tmp/obj-dir/")
                )
                assert (
                    git._main_cmd_opts == {}
                )  # overriding envs didn't override main-opts in parent
                assert (
                    envs_o_git._main_cmd_opts == {}
                )  # overriding envs didn't override main-opts

            def test_override_opts(self, git):
                main_o_git = git.git_opts_override(
                    namespace="ss", git_dir=Path("/tmp/git-dir/.git")
                )
                assert (
                    git._env_vars is None
                )  # overriding opts didn't override envs in parent
                assert (
                    main_o_git._env_vars is None
                )  # overriding opts didn't override envs


# TODO: this goes into vt-commons (maybe in cli package).
def _adjust_opts(
    opts: list[str], prefer_overriding: bool, overriding_opts: list[str]
) -> list[str]:
    """
    Position ``overriding_opts`` after ``opts`` in the returned list when prefer_overriding is ``True``.

    Position ``overriding_opts`` before ``opts`` in the returned list when prefer_overriding is ``False``.

    >>> _adjust_opts(["a", "b"], True, ["c", "d"])
    ['c', 'd', 'a', 'b']

    >>> _adjust_opts(["a", "b"], False, ["c", "d"])
    ['a', 'b', 'c', 'd']

    :param opts: options to adjust according to ``prefer_cli``.
    :param prefer_overriding: positions ``overriding_opts`` after (when ``True``) or before (when ``False``) ``opts``.
    :param overriding_opts: options that will be positioned before or after ``opts``.
    :returns: options with appropriate ordering of ``opts`` and ``overriding_opts`` according to ``prefer_cli``.
    """
    if prefer_overriding:
        opts = overriding_opts + opts
    else:
        opts.extend(overriding_opts)
    return opts


# TODO: complete all the test cases for CLISimpleGitCommand
class TestMainCLIGit:
    """
    Test for ``CLISimpleGitCommand``.
    """

    class TestOnlyCtorCall:
        """
        Tests where the values are directly and exclusively set on ctor and no other setting operation is performed
        after that.
        """

        class TestNoArg:
            def test_opts(self):
                git = CLISimpleGitCommand()
                assert [] == git.build_main_cmd_args()

            def test_envs(self):
                git = CLISimpleGitCommand()
                assert git.build_git_envs() is None

        @pytest.mark.parametrize(
            "opts",
            [
                None,
                [],
                ["--no-replace-objects"],
                ["--paginate", "--git-dir", ".", "--no-replace-objects"],
                ["--"],
            ],
        )
        def test_opts(self, opts):
            git = CLISimpleGitCommand(opts=opts)
            opts = opts or []  # just for opts=None case
            assert git.build_main_cmd_args() == opts

        @pytest.mark.parametrize(
            "envs",
            [
                None,
                {},
                {"GIT_AUTHOR_NAME": "ss"},
                {"GIT_EDITOR": "vi", "GIT_SSH": "/ssh/home/.ssh", "GIT_TRACE": "1"},
                {"GIT_TERMINAL_PROMPT": "0", "GNUPGHOME": "/tmp/path"},
            ],
        )
        def test_envs(self, envs: dict[str, str]):
            git = CLISimpleGitCommand(envs=envs)
            assert git.build_git_envs() == envs

        @pytest.mark.parametrize(
            "opts, envs",
            [
                (None, None),
                ([], {}),
                ([], {"GIT_COMMITTER_NAME": "ss"}),
                ([], {"SSH_HOME": "/ssh/path", "GIT_COMMITTER_NAME": "ss"}),
                (
                    ["--no-pager", "--no-replace-objects"],
                    {"SSH_HOME": "/ssh/path", "GIT_COMMITTER_NAME": "ss"},
                ),
                (["--namespace", "n1", "--paginate"], {}),
                (
                    [
                        "--config-env",
                        "env1=val1",
                        "--config-env",
                        "env2=val2",
                        "--no-replace-objects",
                    ],
                    None,
                ),
            ],
        )
        def test_opts_and_envs(self, opts: list[str], envs: dict[str, str]):
            git = CLISimpleGitCommand(opts=opts, envs=envs)
            opts = opts or []
            assert git.build_git_envs() == envs
            assert git.build_main_cmd_args() == opts

    class TestMainCmdOverrides:
        """
        Tests for programmatically overriding user supplied cli git opts.
        """

        @pytest.mark.parametrize(
            "opts",
            [
                [],
                ["--no-replace-objects"],
                ["--paginate", "--git-dir", ".", "--no-replace-objects"],
                ["-c", "p1=v1", "-c", "p2=v2"],
            ],
        )
        @pytest.mark.parametrize("prefer_cli", [True, False])
        class TestNonOverriding:
            class TestSingleCall:
                def test_single_supplied(self, opts: list[str], prefer_cli: bool):
                    git = CLISimpleGitCommand(
                        opts=opts.copy(), prefer_cli=prefer_cli
                    ).git_opts_override(C=[Path()])
                    overriding_opts = ["-C", str(Path())]
                    opts = _adjust_opts(opts, prefer_cli, overriding_opts)
                    assert git.build_main_cmd_args() == opts

                def test_multiple_supplied(self, opts: list[str], prefer_cli: bool):
                    git = CLISimpleGitCommand(
                        opts=opts.copy(), prefer_cli=prefer_cli
                    ).git_opts_override(
                        namespace="n1", exec_path=Path(), c=dict(p3="v3", p4="v4v5")
                    )
                    overriding_opts = [
                        "--namespace",
                        "n1",
                        "--exec-path=.",
                        "-c",
                        "p3=v3",
                        "-c",
                        "p4=v4v5",
                    ]
                    opts = _adjust_opts(opts, prefer_cli, overriding_opts)
                    assert git.build_main_cmd_args() == opts

            class TestMultipleCalls:
                def test_one_supplied(self, opts: list[str], prefer_cli: bool):
                    git = CLISimpleGitCommand(opts=opts.copy(), prefer_cli=prefer_cli)
                    overriding_opts = [
                        "--exec-path=tmp",
                        "--noglob-pathspecs",
                    ]
                    opts = _adjust_opts(opts, prefer_cli, overriding_opts)
                    assert (
                        git.git_opts_override()
                        .git_opts_override(exec_path=Path("tmp"))
                        .git_opts_override(noglob_pathspecs=True)
                        .build_main_cmd_args()
                        == opts
                    )

                def test_multiple_supplied(self, opts: list[str], prefer_cli: bool):
                    git = CLISimpleGitCommand(opts=opts.copy(), prefer_cli=prefer_cli)
                    overriding_opts = [
                        "--exec-path=tmp",
                        "--noglob-pathspecs",
                        "--no-advice",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                    ]
                    opts = _adjust_opts(opts, prefer_cli, overriding_opts)
                    assert (
                        git.git_opts_override(exec_path=Path("tmp"))
                        .git_opts_override(noglob_pathspecs=True, no_advice=True)
                        .git_opts_override(
                            config_env={"auth": "suhas", "comm": "suyog"}
                        )
                        .build_main_cmd_args()
                        == opts
                    )

            def test_intermixed(self, opts: list[str], prefer_cli: bool):
                git = CLISimpleGitCommand(opts=opts.copy(), prefer_cli=prefer_cli)
                overriding_opts = [
                    "--exec-path=tmp",
                    "--noglob-pathspecs",
                    "--no-advice",
                    "--config-env",
                    "auth=suhas",
                    "--config-env",
                    "comm=suyog",
                    "--no-pager",
                ]
                opts = _adjust_opts(opts, prefer_cli, overriding_opts)
                assert (
                    git.git_opts_override(exec_path=Path("tmp"))
                    .git_opts_override(noglob_pathspecs=True, no_advice=True)
                    .git_opts_override(config_env={"auth": "suhas", "comm": "suyog"})
                    .git_opts_override(no_pager=True)
                    .build_main_cmd_args()
                    == opts
                )

        class TestOverrideValues:
            def test_unset_value_alone(self):
                """
                only --exec-path is set in first ``git_opts_override()`` call and is unset in next ``git_opts_override()`` call.
                """
                git = CLISimpleGitCommand(opts=["--no-pager"])
                assert git.git_opts_override(exec_path=Path("tmp")).git_opts_override(
                    exec_path=UNSET
                ).build_main_cmd_args() == ["--no-pager"]

            def test_override_conflicting_value_alone(self):
                """
                only --exec-path is set in first ``git_opts_override()`` call and is unset in next ``git_opts_override()`` call
                but is set from before in the ctor.
                """
                opts = ["--exec-path=" + str(Path("tmp", "exec"))]
                git = CLISimpleGitCommand(opts=opts.copy())
                assert (
                    git.git_opts_override(exec_path=Path("tmp"))
                    .git_opts_override(exec_path=UNSET)
                    .build_main_cmd_args()
                    == opts
                )

            @pytest.mark.parametrize("prefer_cli", [True, False])
            def test_unset_value_defined_with_others(self, prefer_cli):
                """
                -C and --exec-path is set in first ``git_opts_override()`` call and is unset in next ``git_opts_override()`` call.
                """
                opts = ["--no-pager"]
                git = CLISimpleGitCommand(opts=["--no-pager"], prefer_cli=prefer_cli)
                opts = _adjust_opts(opts, prefer_cli, ["-C", str(Path("."))])
                assert (
                    git.git_opts_override(exec_path=Path("tmp"), C=[Path()])
                    .git_opts_override(exec_path=UNSET)
                    .build_main_cmd_args()
                    == opts
                )

            @pytest.mark.parametrize("prefer_cli", [True, False])
            def test_override_conflicting_value_defined_with_others(self, prefer_cli):
                """
                -C and --exec-path is set in first ``git_opts_override()`` call and is unset in next ``git_opts_override()`` call
                but is set from before in the ctor.
                """
                opts = ["--exec-path=" + str(Path("tmp", "exec"))]
                git = CLISimpleGitCommand(opts=opts.copy(), prefer_cli=prefer_cli)
                opts = _adjust_opts(opts, prefer_cli, ["-C", str(Path("."))])
                assert (
                    git.git_opts_override(exec_path=Path("tmp"), C=[Path()])
                    .git_opts_override(exec_path=UNSET)
                    .build_main_cmd_args()
                    == opts
                )

            class TestMultipleCalls:
                def test_unset_value_on_last_call(self):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in last ``git_opts_override()`` call.
                    """
                    git = SimpleGitCommand()
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                    ]

                def test_unset_value_on_non_last_call(self):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * --no-replace-objects is set in last ``git_opts_override()`` call.
                    """
                    git = SimpleGitCommand()
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).git_opts_override(
                        no_replace_objects=True
                    ).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                        "--no-replace-objects",
                    ]

                def test_no_value_on_non_last_call(self):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * no value given to last ``git_opts_override()`` call.
                    """
                    git = SimpleGitCommand()
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(
                        exec_path=UNSET
                    ).git_opts_override().build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                    ]

                def test_re_set_value_on_non_last_call(self):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * --no-replace-objects is set in last ``git_opts_override()`` call.
                    """
                    git = SimpleGitCommand()
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).git_opts_override(
                        exec_path=Path()
                    ).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                        "--exec-path=.",
                    ]

        class TestIndividualMethods:
            class TestSmallC:
                @pytest.mark.parametrize(
                    "input_dict,expected",
                    [
                        # Simple key-value
                        ({"foo.bar": "baz"}, ["-c", "foo.bar=baz"]),
                        # Empty string value
                        ({"foo.bar": ""}, ["-c", "foo.bar="]),
                        # Boolean True (no equals sign)
                        ({"foo.bar": True}, ["-c", "foo.bar"]),
                        # Boolean False (explicit empty string)
                        ({"foo.bar": False}, ["-c", "foo.bar="]),
                        # None (treated as True)
                        ({"foo.bar": None}, ["-c", "foo.bar"]),
                        # Mixed values
                        (
                            {
                                "a.b": "x",
                                "c.d": "",
                                "e.f": True,
                                "g.h": False,
                                "i.j": None,
                            },
                            [
                                "-c",
                                "a.b=x",
                                "-c",
                                "c.d=",
                                "-c",
                                "e.f",
                                "-c",
                                "g.h=",
                                "-c",
                                "i.j",
                            ],
                        ),
                        # Empty config (no args)
                        ({}, []),
                        # c is None
                        (None, []),
                        # c is UNSET
                        (UNSET, []),
                        # Missing key
                        ({}, []),
                        # UNSET should remove the key
                        (
                            {"foo.bar": "value", "bar.baz": UNSET},
                            ["-c", "foo.bar=value"],
                        ),
                        # All keys are unset
                        ({"foo.bar": UNSET}, []),
                        # Mixed unset, true, false
                        (
                            {"a.b": UNSET, "b.c": True, "c.d": False},
                            ["-c", "b.c", "-c", "c.d="],
                        ),
                    ],
                )
                def test_main_cmd_c_args(self, input_dict, expected):
                    git = SimpleGitCommand().git_opts_override(c=input_dict)
                    assert git._main_cmd_small_c_args() == expected

    class TestEnvOverrides:
        class TestSupplied:
            class TestSameCall:
                @pytest.mark.parametrize("prefer_cli", [True, False])
                def test_one_supplied(self, prefer_cli):
                    git = CLISimpleGitCommand(
                        envs=dict(GIT_AUTHOR_NAME="ss"), prefer_cli=prefer_cli
                    )
                    assert git.git_envs_override(GIT_TRACE=True).build_git_envs() == {
                        "GIT_AUTHOR_NAME": "ss",
                        "GIT_TRACE": "True",
                    }

                def test_multiple_supplied(self):
                    git = SimpleGitCommand()
                    assert git.git_envs_override(
                        GIT_TRACE=1, GIT_DIR=Path("/tmp/git-dir/"), GIT_EDITOR="vim"
                    ).build_git_envs() == {
                        "GIT_TRACE": "1",
                        "GIT_DIR": str(Path("/tmp/git-dir")),
                        "GIT_EDITOR": "vim",
                    }

                class TestMainOptMixed:
                    def test_one_supplied_main_opts_last_call(self):
                        git = SimpleGitCommand()
                        assert git.git_envs_override(GIT_TRACE=True).git_opts_override(
                            no_pager=True
                        ).build_git_envs() == {"GIT_TRACE": "True"}

                    def test_one_supplied_main_opts_non_last_call(self):
                        git = SimpleGitCommand()
                        assert git.git_opts_override(no_pager=True).git_envs_override(
                            GIT_TRACE=True
                        ).build_git_envs() == {"GIT_TRACE": "True"}

                    def test_multiple_supplied_main_opts_first(self):
                        git = SimpleGitCommand()
                        assert git.git_opts_override(no_advice=True).git_envs_override(
                            GIT_TRACE=1, GIT_DIR=Path("/tmp/git-dir/"), GIT_EDITOR="vim"
                        ).build_git_envs() == {
                            "GIT_TRACE": "1",
                            "GIT_DIR": str(Path("/tmp/git-dir")),
                            "GIT_EDITOR": "vim",
                        }

                    def test_multiple_supplied_main_opts_last(self):
                        git = SimpleGitCommand()
                        assert git.git_envs_override(
                            GIT_TRACE=1, GIT_DIR=Path("/tmp/git-dir/"), GIT_EDITOR="vim"
                        ).git_opts_override(no_advice=True).build_git_envs() == {
                            "GIT_TRACE": "1",
                            "GIT_DIR": str(Path("/tmp/git-dir")),
                            "GIT_EDITOR": "vim",
                        }

        class TestMultipleCalls:
            def test_one_supplied(self):
                git = SimpleGitCommand()
                assert git.git_envs_override().git_envs_override(
                    GIT_TRACE_SETUP=2
                ).git_envs_override().build_git_envs() == {"GIT_TRACE_SETUP": "2"}

            def test_one_supplied_more_calls(self):
                git = SimpleGitCommand()
                assert git.git_envs_override().git_envs_override(
                    GIT_TRACE_SETUP=2
                ).git_envs_override(GIT_ADVICE=False).build_git_envs() == {
                    "GIT_TRACE_SETUP": "2",
                    "GIT_ADVICE": "False",
                }

            def test_multiple_supplied(self):
                git = SimpleGitCommand()
                assert git.git_envs_override(
                    GIT_SSH=Path("/tmp/SSH")
                ).git_envs_override(
                    GIT_TERMINAL_PROMPT=1, GIT_NO_REPLACE_OBJECTS=True
                ).git_envs_override(
                    GIT_ALTERNATE_OBJECT_DIRECTORIES=Path("/tmp/alter")
                ).build_git_envs() == {
                    "GIT_SSH": str(Path("/tmp/SSH")),
                    "GIT_TERMINAL_PROMPT": "1",
                    "GIT_NO_REPLACE_OBJECTS": "True",
                    "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(Path("/tmp/alter")),
                }

            class TestMainOptsMixed:
                def test_one_supplied(self):
                    git = SimpleGitCommand()
                    assert (
                        git.git_envs_override()
                        .git_opts_override()
                        .git_envs_override(GIT_TRACE_SETUP=2)
                        .git_envs_override()
                        .git_opts_override(noglob_pathspecs=True, icase_pathspecs=False)
                        .build_git_envs()
                        == {"GIT_TRACE_SETUP": "2"}
                    )

                def test_one_supplied_more_calls(self):
                    git = SimpleGitCommand()
                    assert git.git_envs_override().git_opts_override(
                        exec_path=Path("/tmp/git-dir")
                    ).git_envs_override(GIT_TRACE_SETUP=2).git_envs_override(
                        GIT_ADVICE=False
                    ).git_opts_override(
                        noglob_pathspecs=True, icase_pathspecs=False
                    ).build_git_envs() == {
                        "GIT_TRACE_SETUP": "2",
                        "GIT_ADVICE": "False",
                    }

                def test_multiple_supplied(self):
                    git = SimpleGitCommand()
                    assert git.git_envs_override(
                        GIT_SSH=Path("/tmp/SSH")
                    ).git_opts_override(
                        exec_path=Path("/tmp/git-dir")
                    ).git_envs_override(
                        GIT_TERMINAL_PROMPT=1, GIT_NO_REPLACE_OBJECTS=True
                    ).git_envs_override(
                        GIT_ALTERNATE_OBJECT_DIRECTORIES=Path("/tmp/alter")
                    ).build_git_envs() == {
                        "GIT_SSH": str(Path("/tmp/SSH")),
                        "GIT_TERMINAL_PROMPT": "1",
                        "GIT_NO_REPLACE_OBJECTS": "True",
                        "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(Path("/tmp/alter")),
                    }

        class TestOverrideValues:
            def test_unset_value_alone(self):
                """
                only GIT_DIR is set in first ``git_envs_override()`` call and is unset in next ``git_envs_override()`` call.
                """
                git = SimpleGitCommand()
                assert (
                    git.git_envs_override(GIT_DIR=Path("tmp"))
                    .git_envs_override(GIT_DIR=UNSET)
                    .build_git_envs()
                    == {}
                )

            def test_unset_value_defined_with_others(self):
                """
                GIT_DIR and GIT_ADVICE is set in first ``git_envs_override()`` call and is unset in next ``git_envs_override()`` call.
                """
                git = SimpleGitCommand()
                assert git.git_envs_override(
                    GIT_DIR=Path("tmp"), GIT_TRACE=2, GIT_ADVICE=0
                ).git_envs_override(GIT_DIR=UNSET).build_git_envs() == {
                    "GIT_TRACE": "2",
                    "GIT_ADVICE": "0",
                }

            class TestMultipleCalls:
                def test_unset_value_on_last_call(self):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in last ``git_opts_override()`` call.
                    """
                    git = SimpleGitCommand()
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                    ]

                def test_unset_value_on_non_last_call(self):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * --no-replace-objects is set in last ``git_opts_override()`` call.
                    """
                    git = SimpleGitCommand()
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).git_opts_override(
                        no_replace_objects=True
                    ).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                        "--no-replace-objects",
                    ]

                def test_no_value_on_non_last_call(self):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * no value given to last ``git_opts_override()`` call.
                    """
                    git = SimpleGitCommand()
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(
                        exec_path=UNSET
                    ).git_opts_override().build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                    ]

                def test_re_set_value_on_non_last_call(self):
                    """
                    * -C and --exec-path is set in first ``git_opts_override()`` call.
                    * --config-env is set in the next ``git_opts_override()`` call.
                    * --exec-path is unset in next ``git_opts_override()`` call.
                    * --no-replace-objects is set in last ``git_opts_override()`` call.
                    """
                    git = SimpleGitCommand()
                    assert git.git_opts_override(
                        exec_path=Path("tmp"), C=[Path()]
                    ).git_opts_override(
                        config_env={"auth": "suhas", "comm": "suyog"}
                    ).git_opts_override(exec_path=UNSET).git_opts_override(
                        exec_path=Path()
                    ).build_main_cmd_args() == [
                        "-C",
                        ".",
                        "--config-env",
                        "auth=suhas",
                        "--config-env",
                        "comm=suyog",
                        "--exec-path=.",
                    ]

        class TestIndividualMethods:
            class TestSmallC:
                @pytest.mark.parametrize(
                    "input_dict,expected",
                    [
                        # Simple key-value
                        ({"foo.bar": "baz"}, ["-c", "foo.bar=baz"]),
                        # Empty string value
                        ({"foo.bar": ""}, ["-c", "foo.bar="]),
                        # Boolean True (no equals sign)
                        ({"foo.bar": True}, ["-c", "foo.bar"]),
                        # Boolean False (explicit empty string)
                        ({"foo.bar": False}, ["-c", "foo.bar="]),
                        # None (treated as True)
                        ({"foo.bar": None}, ["-c", "foo.bar"]),
                        # Mixed values
                        (
                            {
                                "a.b": "x",
                                "c.d": "",
                                "e.f": True,
                                "g.h": False,
                                "i.j": None,
                            },
                            [
                                "-c",
                                "a.b=x",
                                "-c",
                                "c.d=",
                                "-c",
                                "e.f",
                                "-c",
                                "g.h=",
                                "-c",
                                "i.j",
                            ],
                        ),
                        # Empty config (no args)
                        ({}, []),
                        # c is None
                        (None, []),
                        # c is UNSET
                        (UNSET, []),
                        # Missing key
                        ({}, []),
                        # UNSET should remove the key
                        (
                            {"foo.bar": "value", "bar.baz": UNSET},
                            ["-c", "foo.bar=value"],
                        ),
                        # All keys are unset
                        ({"foo.bar": UNSET}, []),
                        # Mixed unset, true, false
                        (
                            {"a.b": UNSET, "b.c": True, "c.d": False},
                            ["-c", "b.c", "-c", "c.d="],
                        ),
                    ],
                )
                def test_main_cmd_c_args(self, input_dict, expected):
                    git = SimpleGitCommand().git_opts_override(c=input_dict)
                    assert git._main_cmd_small_c_args() == expected

    class TestOptsEnvMixedOverrides:
        class TestNoOverrides:
            def test_leaves_envs_empty(self):
                git = SimpleGitCommand()
                assert git._env_vars is None

            def test_leaves_opts_empty(self):
                git = SimpleGitCommand()
                assert git._main_cmd_opts == {}

        class TestOverridingPropDoesNotAffectParentProps:
            """
            Overriding properties using *_override() methods do not change the properties of the objects which they've
            overridden, instead a new object with the overridden properties is returned.
            """

            class TestEnvs:
                def test_once(self):
                    git = SimpleGitCommand()
                    envs_o_git = git.git_envs_override(
                        GIT_AUTHOR_NAME="ss", GIT_OBJECT_DIRECTORY=Path("/tmp/obj-dir/")
                    )
                    assert (
                        git._env_vars is None
                    )  # parent ``git`` object protected properties still empty.
                    assert envs_o_git._env_vars == {
                        "GIT_AUTHOR_NAME": "ss",
                        "GIT_OBJECT_DIRECTORY": Path("/tmp/obj-dir/"),
                    }

                def test_twice(self):
                    git = SimpleGitCommand()
                    envs_o_git = git.git_envs_override(
                        GIT_AUTHOR_NAME="ss", GIT_OBJECT_DIRECTORY=Path("/tmp/obj-dir/")
                    )
                    envs_o_o_git = envs_o_git.git_envs_override(GIT_SSH_COMMAND="gpg")
                    assert (
                        git._env_vars is None
                    )  # ancestor ``git`` object protected properties still empty.
                    assert envs_o_git._env_vars == {
                        "GIT_AUTHOR_NAME": "ss",
                        "GIT_OBJECT_DIRECTORY": Path("/tmp/obj-dir/"),
                    }  # parent git protected properties still not overridden
                    assert envs_o_o_git._env_vars == {
                        "GIT_AUTHOR_NAME": "ss",
                        "GIT_OBJECT_DIRECTORY": Path("/tmp/obj-dir/"),
                        "GIT_SSH_COMMAND": "gpg",
                    }  # new property added in child object

            class TestOpts:
                def test_once(self):
                    git = SimpleGitCommand()
                    main_o_git = git.git_opts_override(
                        namespace="ss", git_dir=Path("/tmp/git-dir/.git")
                    )
                    assert (
                        git._main_cmd_opts == {}
                    )  # parent ``git`` object protected properties still empty.
                    assert main_o_git._main_cmd_opts == {
                        "namespace": "ss",
                        "git_dir": Path("/tmp/git-dir/.git"),
                    }

                def test_twice(self):
                    git = SimpleGitCommand()
                    main_o_git = git.git_opts_override(
                        namespace="ss", git_dir=Path("/tmp/git-dir/.git")
                    )
                    main_o_o_git = main_o_git.git_opts_override(paginate=True)
                    assert (
                        git._main_cmd_opts == {}
                    )  # ancestor ``git`` object protected properties still empty.
                    assert main_o_git._main_cmd_opts == {
                        "namespace": "ss",
                        "git_dir": Path("/tmp/git-dir/.git"),
                    }  # parent git protected properties still not overridden
                    assert main_o_o_git._main_cmd_opts == {
                        "namespace": "ss",
                        "git_dir": Path("/tmp/git-dir/.git"),
                        "paginate": True,
                    }  # new property added in child object

        class TestOverridingOneDoesNotAffectOther:
            def test_override_envs(self):
                git = SimpleGitCommand()
                envs_o_git = git.git_envs_override(
                    GIT_AUTHOR_NAME="ss", GIT_OBJECT_DIRECTORY=Path("/tmp/obj-dir/")
                )
                assert (
                    git._main_cmd_opts == {}
                )  # overriding envs didn't override main-opts in parent
                assert (
                    envs_o_git._main_cmd_opts == {}
                )  # overriding envs didn't override main-opts

            def test_override_opts(self):
                git = SimpleGitCommand()
                main_o_git = git.git_opts_override(
                    namespace="ss", git_dir=Path("/tmp/git-dir/.git")
                )
                assert (
                    git._env_vars is None
                )  # overriding opts didn't override envs in parent
                assert (
                    main_o_git._env_vars is None
                )  # overriding opts didn't override envs


class TestLsTreeSubcmd:
    # TODO: refactor when commit_subcmd is implemented.
    def test_ls_tree(self, repo_local):
        git = SimpleGitCommand(repo_local)
        Path(repo_local, "a-file").write_text("a-file")
        git.add_subcmd().add(".")
        git.subcmd_unchecked().run(["config", "--local", "user.name", "suhas"])
        git.subcmd_unchecked().run(
            ["config", "--local", "user.email", "suhas@example.com"]
        )
        git.subcmd_unchecked().run(["commit", "-m", "committed a-file"])
        assert (
            git.ls_tree_subcmd().ls_tree("HEAD")
            == "100644 blob 7c35e066a9001b24677ae572214d292cebc55979	a-file"
        )

    @pytest.mark.parametrize(
        "fmt, res",
        [
            (
                "%(objectmode) %(objecttype) %(objectname) %(objectsize:padded)%x09%(path)",
                "100644 blob 7c35e066a9001b24677ae572214d292cebc55979       6	a-file",
            ),
            (
                "%(objectmode) %(objecttype) %(objectname) %(objectsize)%x09%(path)",
                "100644 blob 7c35e066a9001b24677ae572214d292cebc55979 6	a-file",
            ),
            (
                "'%(objecttype) %(objectmode) %(objectname) %(objectsize)%x09%(path)'",
                "'blob 100644 7c35e066a9001b24677ae572214d292cebc55979 6	a-file'",
            ),
            (
                '"%(objecttype) %(objectmode) %(objectname) %(objectsize)%x09%(path)"',
                '"blob 100644 7c35e066a9001b24677ae572214d292cebc55979 6	a-file"',
            ),
        ],
    )
    def test_ls_tree_custom_fmt(self, repo_local, fmt, res):
        git = SimpleGitCommand(repo_local)
        Path(repo_local, "a-file").write_text("a-file")
        git.add_subcmd().add(".")
        git.subcmd_unchecked().run(["config", "--local", "user.name", "suhas"])
        git.subcmd_unchecked().run(
            ["config", "--local", "user.email", "suhas@example.com"]
        )
        git.subcmd_unchecked().run(["commit", "-m", "committed a-file"])
        assert git.ls_tree_subcmd().ls_tree("HEAD", format_=fmt) == res

    class TestArgValidation:
        @pytest.mark.parametrize(
            "tree_ish",
            [
                True,
                False,
                20,
                -90.0,
                None,
                ["tree", "ish"],
                {"key": "value"},
                (1, 2, 3),
                {1, 2},
                bytes("tree", "utf-8"),
                b"HEAD",
                object(),
            ],
        )
        def test_tree_ish_must_be_str(self, tree_ish):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand().ls_tree_subcmd().ls_tree(tree_ish)  # type: ignore[arg-type] # expects str and provided Any
            assert e.value.exit_code == ERR_DATA_FORMAT_ERR

        @pytest.mark.parametrize("abbrev", ["abc", True, 5.5, [5], None])
        def test_abbrev_must_be_int(self, abbrev):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand().ls_tree_subcmd().ls_tree("HEAD", abbrev=abbrev)  # type: ignore[arg-type] # expects int, provided Any
            assert e.value.exit_code == ERR_DATA_FORMAT_ERR

        @pytest.mark.parametrize("abbrev", [-1, 41, 100])
        def test_abbrev_must_be_in_range(self, abbrev):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand().ls_tree_subcmd().ls_tree("HEAD", abbrev=abbrev)
            assert e.value.exit_code == ERR_INVALID_USAGE

        @pytest.mark.parametrize(
            "format_",
            [10, True, None, ["format"], {"format": "value"}, 5.5, b"%(objectname)"],
        )
        def test_format_must_be_str(self, format_):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand().ls_tree_subcmd().ls_tree("HEAD", format_=format_)  # type: ignore[arg-type] # expects str, provided Any
            assert e.value.exit_code == ERR_DATA_FORMAT_ERR

        @pytest.mark.parametrize(
            "path",
            [
                "src/",
                123,
                None,
                [1, 2, 3],
                [None, "file"],
                [b"bytes"],
                (["tuple"],),
                {"a", "b"},
            ],
        )
        def test_path_must_be_list_of_strings(self, path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand().ls_tree_subcmd().ls_tree("HEAD", path=path)  # type: ignore[arg-type] # expects list[str], provided Any
            assert e.value.exit_code == ERR_DATA_FORMAT_ERR


def test_version():
    git = SimpleGitCommand()
    assert "git version 2" in git.version().version()


def test_version_build_info():
    git = SimpleGitCommand()
    git.version_subcmd().version(build_options=True).build_options()


def test_version_build_options():
    git = SimpleGitCommand()
    version_build_info = git.version_subcmd().version(build_options=True)
    assert "git version 2" in version_build_info.version()
    assert "cpu" in version_build_info.build_options()
    assert "shell-path" in version_build_info.build_options()
    git.version_subcmd().git_opts_override().git_opts_override(no_advice=True)
    ano_build_info = git.version_subcmd().git_opts_override(namespace="suhas").version(
        build_options=True
    )
    assert "git version 2" in ano_build_info.version()
    assert "cpu" in ano_build_info.build_options()
    assert "shell-path" in ano_build_info.build_options()


class TestAddSubcmd:
    def test_add(self, repo_local):
        Path(repo_local, "a-file").write_text("a-file")
        git = SimpleGitCommand(repo_local)
        git.add_subcmd().add(".")
        assert (
            "a-file"
            in git.subcmd_unchecked().run(
                ["diff", "--cached", "--name-only"],
                cwd=repo_local,
                text=True,
            ).stdout
        )

    def test_with_pathspec(self, repo_local):
        Path(repo_local, "a-file").write_text("a-file")
        Path(repo_local, "b-file").write_text("b-file")
        git = SimpleGitCommand(repo_local)
        git.add_subcmd().add("*-file")
        indexed_files = git.subcmd_unchecked().run(
            ["diff", "--cached", "--name-only"],
            text=True,
        ).stdout
        assert "a-file" in indexed_files
        assert "b-file" in indexed_files

    def test_with_pathspecs(self, repo_local):
        Path(repo_local, "a-file").write_text("a-file")
        Path(repo_local, "b-file").write_text("b-file")
        git = SimpleGitCommand(repo_local)
        git.add_subcmd().add("a-file", "b-file")
        indexed_files = git.subcmd_unchecked().run(
            ["diff", "--cached", "--name-only"],
            text=True,
        ).stdout
        assert "a-file" in indexed_files
        assert "b-file" in indexed_files

    def test_with_pathspec_from_file(self, repo_local, tmp_path):
        Path(repo_local, "a-file").write_text("a-file")
        Path(repo_local, "b-file").write_text("b-file")
        pathspec_file = Path(tmp_path, "pathspec-file.txt")
        pathspec_file.write_text("*-file")
        git = SimpleGitCommand(repo_local)
        git.add_subcmd().add(pathspec_from_file=pathspec_file)
        indexed_files = git.subcmd_unchecked().run(
            ["diff", "--cached", "--name-only"],
            text=True,
        ).stdout
        assert "a-file" in indexed_files
        assert "b-file" in indexed_files


def _sha1_object_hash(obj_type: str, data: bytes) -> str:
    return hashlib.sha1(f"{obj_type} {len(data)}\0".encode() + data).hexdigest()


class TestHashObjectSubcmd:
    def test_one_file(self, repo_local):
        Path(repo_local, "a-file").write_bytes(b"a-file")
        git = SimpleGitCommand(repo_local)
        hashed = git.hash_object_subcmd().hash_object(Path(repo_local, "a-file"))
        assert hashed == _sha1_object_hash("blob", b"a-file")
        assert isinstance(hashed, str)

    def test_multiple_files(self, repo_local):
        Path(repo_local, "a-file").write_bytes(b"a-file")
        Path(repo_local, "b-file").write_bytes(b"b-file")
        git = SimpleGitCommand(repo_local)
        hashed = git.hash_object_subcmd().hash_object(
            Path(repo_local, "a-file"), Path(repo_local, "b-file")
        )
        assert hashed == [
            _sha1_object_hash("blob", b"a-file"),
            _sha1_object_hash("blob", b"b-file"),
        ]

    def test_no_filters(self, repo_local):
        Path(repo_local, "a-file").write_bytes(b"a-file")
        git = SimpleGitCommand(repo_local)
        hashed = git.hash_object_subcmd().hash_object(Path(repo_local, "a-file"), no_filters=True)
        assert hashed == _sha1_object_hash("blob", b"a-file")

    def test_literally(self, repo_local):
        Path(repo_local, "a-file").write_bytes(b"a-file")
        git = SimpleGitCommand(repo_local)
        hashed = git.hash_object_subcmd().hash_object(
            Path(repo_local, "a-file"), literally=True, no_filters=True
        )
        assert hashed == _sha1_object_hash("blob", b"a-file")

    def test_type(self, repo_local):
        Path(repo_local, "a-file").write_bytes(b"a-file")
        git = SimpleGitCommand(repo_local)
        hashed = git.hash_object_subcmd().hash_object(
            Path(repo_local, "a-file"), t="commit", literally=True
        )
        assert hashed == _sha1_object_hash("commit", b"a-file")

    def test_path(self, repo_local):
        Path(repo_local, "a-file").write_bytes(b"a-file")
        git = SimpleGitCommand(repo_local)
        hashed = git.hash_object_subcmd().hash_object(
            Path(repo_local, "a-file"), path=Path("filters/a-file")
        )
        assert hashed == _sha1_object_hash("blob", b"a-file")

    def test_stdin(self, repo_local):
        Path(repo_local, "a-file").write_bytes(b"a-file")
        git = SimpleGitCommand(repo_local)
        hashed = git.hash_object_subcmd().hash_object(
            Path(repo_local, "a-file"), stdin=b"from-stdin"
        )
        assert hashed == [
            _sha1_object_hash("blob", b"from-stdin"),
            _sha1_object_hash("blob", b"a-file"),
        ]

    def test_stdin_only(self, repo_local):
        git = SimpleGitCommand(repo_local)
        hashed = git.hash_object_subcmd().hash_object(stdin=b"from-stdin")
        assert hashed == _sha1_object_hash("blob", b"from-stdin")
        assert isinstance(hashed, str)

    def test_stdin_only_with_path(self, repo_local):
        git = SimpleGitCommand(repo_local)
        hashed = git.hash_object_subcmd().hash_object(
            stdin=b"from-stdin", path=Path("filters/a-file")
        )
        assert hashed == _sha1_object_hash("blob", b"from-stdin")

    def test_stdin_paths(self, repo_local):
        Path(repo_local, "a-file").write_bytes(b"a-file")
        Path(repo_local, "b-file").write_bytes(b"b-file")
        git = SimpleGitCommand(repo_local)
        hashed = git.hash_object_subcmd().hash_object(
            stdin_paths=[Path(repo_local, "a-file"), Path(repo_local, "b-file")]
        )
        assert hashed == [
            _sha1_object_hash("blob", b"a-file"),
            _sha1_object_hash("blob", b"b-file"),
        ]

    class TestMultiHashObjects:
        def test_multiple_stdins(self, repo_local):
            git = SimpleGitCommand(repo_local)
            hashed = git.hash_object_subcmd().multi_hash_objects(b"from-a", b"from-b", b"from-c")
            assert hashed == [
                _sha1_object_hash("blob", b"from-a"),
                _sha1_object_hash("blob", b"from-b"),
                _sha1_object_hash("blob", b"from-c"),
            ]

        def test_single_stdin_returns_list(self, repo_local):
            git = SimpleGitCommand(repo_local)
            hashed = git.hash_object_subcmd().multi_hash_objects(b"only")
            assert hashed == [_sha1_object_hash("blob", b"only")]
            assert isinstance(hashed, list)

        def test_empty_bytes(self, repo_local):
            git = SimpleGitCommand(repo_local)
            hashed = git.hash_object_subcmd().multi_hash_objects(b"", b"x")
            assert hashed == [
                _sha1_object_hash("blob", b""),
                _sha1_object_hash("blob", b"x"),
            ]

        def test_no_filters(self, repo_local):
            git = SimpleGitCommand(repo_local)
            hashed = git.hash_object_subcmd().multi_hash_objects(
                b"from-a", b"from-b", no_filters=True
            )
            assert hashed == [
                _sha1_object_hash("blob", b"from-a"),
                _sha1_object_hash("blob", b"from-b"),
            ]

        def test_type_and_literally(self, repo_local):
            git = SimpleGitCommand(repo_local)
            hashed = git.hash_object_subcmd().multi_hash_objects(
                b"from-a", b"from-b", t="commit", literally=True
            )
            assert hashed == [
                _sha1_object_hash("commit", b"from-a"),
                _sha1_object_hash("commit", b"from-b"),
            ]

        def test_outside_git_repository(self, tmp_path):
            git = SimpleGitCommand(tmp_path)
            hashed = git.hash_object_subcmd().multi_hash_objects(b"from-a", b"from-b")
            assert hashed == [
                _sha1_object_hash("blob", b"from-a"),
                _sha1_object_hash("blob", b"from-b"),
            ]

        def test_supplied_tmpdir(self, repo_local, tmp_path):
            git = SimpleGitCommand(repo_local)
            hashed = git.hash_object_subcmd().multi_hash_objects(
                b"from-a", b"from-b", tmpdir=tmp_path
            )
            assert hashed == [
                _sha1_object_hash("blob", b"from-a"),
                _sha1_object_hash("blob", b"from-b"),
            ]
            assert (tmp_path / "stdin-0").read_bytes() == b"from-a"
            assert (tmp_path / "stdin-1").read_bytes() == b"from-b"

        def test_writing(self, repo_local):
            git = SimpleGitCommand(repo_local)
            hashed = git.writing_hash_object_subcmd().multi_hash_objects(
                b"from-a", b"from-b", w=True
            )
            assert hashed == [
                _sha1_object_hash("blob", b"from-a"),
                _sha1_object_hash("blob", b"from-b"),
            ]
            with git.session(cat_file=["cat-file", "--batch"]) as ses:
                for object_hash in hashed:
                    _, typ, _, content = cat_file_data(
                        ses.commands.cat_file, object_hash.encode()
                    )
                    assert typ == b"blob"
                    assert content in {b"from-a", b"from-b"}

        def test_writing_without_w_does_not_persist(self, repo_local):
            git = SimpleGitCommand(repo_local)
            hashed = git.writing_hash_object_subcmd().multi_hash_objects(
                b"from-a", w=False
            )
            assert hashed == [_sha1_object_hash("blob", b"from-a")]
            with pytest.raises(GitCmdException):
                git.subcmd_unchecked().run(
                    ["cat-file", "-t", hashed[0]],
                    text=True,
                )

        def test_writing_outside_git_repository(self, tmp_path):
            git = SimpleGitCommand(tmp_path)
            with pytest.raises(GitCmdException):
                git.writing_hash_object_subcmd().multi_hash_objects(b"from-a", w=True)

        def test_via_writing_property(self, repo_local):
            git = SimpleGitCommand(repo_local)
            hashed = git.hash_object_subcmd().writing().multi_hash_objects(
                b"from-a", b"from-b", w=True
            )
            assert hashed == [
                _sha1_object_hash("blob", b"from-a"),
                _sha1_object_hash("blob", b"from-b"),
            ]

    def test_writing(self, repo_local):
        Path(repo_local, "a-file").write_bytes(b"a-file")
        git = SimpleGitCommand(repo_local)
        hashed = git.writing_hash_object_subcmd().hash_object(Path("a-file"), w=True)
        assert hashed == _sha1_object_hash("blob", b"a-file")
        obj_type = git.subcmd_unchecked().run(
            ["cat-file", "-t", hashed],
            text=True,
        ).stdout.strip()
        assert obj_type == "blob"

    def test_hashing_outside_git_repository(self, tmp_path):
        Path(tmp_path, "a-file").write_bytes(b"a-file")
        git = SimpleGitCommand(tmp_path)
        hashed = git.hash_object_subcmd().hash_object(Path(tmp_path, "a-file"))
        assert hashed == _sha1_object_hash("blob", b"a-file")

    def test_writing_outside_git_repository(self, tmp_path):
        Path(tmp_path, "a-file").write_bytes(b"a-file")
        git = SimpleGitCommand(tmp_path)
        with pytest.raises(GitCmdException):
            git.writing_hash_object_subcmd().hash_object(Path("a-file"), w=True)

    class TestArgValidation:
        def test_file_path_or_stdin_required(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object() # type: ignore[arg-type]
            assert e.value.exit_code == ERR_INVALID_USAGE
            assert "file_path" in str(e.value)
            assert "stdin" in str(e.value)

        def test_file_and_stdin_paths(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object(  # type: ignore[arg-type]
                    Path("a-file"), stdin_paths=[Path("b-file")]
                )
            assert e.value.exit_code == ERR_INVALID_USAGE

        def test_stdin_and_stdin_paths(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object(  # type: ignore[arg-type]
                    stdin=b"x", stdin_paths=[Path("a-file")]
                )
            assert e.value.exit_code == ERR_INVALID_USAGE

        def test_path_and_no_filters(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object(  # type: ignore[arg-type]
                    Path("a-file"), path=Path("p"), no_filters=True
                )
            assert e.value.exit_code == ERR_INVALID_USAGE

        def test_path_and_stdin_paths(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object(  # type: ignore[arg-type]
                    path=Path("p"), stdin_paths=[Path("a-file")]
                )
            assert e.value.exit_code == ERR_INVALID_USAGE

        def test_file_path_must_be_path(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object("a-file")  # type: ignore[arg-type]
            assert e.value.exit_code == ERR_DATA_FORMAT_ERR

        def test_extra_file_path_must_be_path(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object( # type: ignore[arg-type]
                    Path("a-file"), "b-file"
                )
            assert e.value.exit_code == ERR_DATA_FORMAT_ERR

        def test_path_must_be_path(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object( # type: ignore[arg-type]
                    Path("a-file"), path="filters/a-file"
                )
            assert e.value.exit_code == ERR_DATA_FORMAT_ERR

        def test_invalid_type(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object( # type: ignore[arg-type]
                    Path("a-file"), t="blobb"
                )
            assert e.value.exit_code == ERR_INVALID_USAGE

        @pytest.mark.parametrize("flag", ["no_filters", "literally"])
        def test_bool_flags_must_be_bool(self, tmp_path, flag):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object(
                    Path("a-file"), **{flag: "yes"}  # type: ignore[arg-type]
                )
            assert e.value.exit_code == ERR_DATA_FORMAT_ERR

        def test_w_must_be_bool(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).writing_hash_object_subcmd().hash_object( # type: ignore[arg-type]
                    Path("a-file"), w="yes"
                )
            assert e.value.exit_code == ERR_DATA_FORMAT_ERR

        def test_stdin_must_be_bytes(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object( # type: ignore[arg-type]
                    Path("a-file"), stdin="not-bytes"
                )
            assert e.value.exit_code == ERR_DATA_FORMAT_ERR

        def test_stdin_paths_must_be_list_of_paths(self, tmp_path):
            with pytest.raises(GitExitingException) as e:
                SimpleGitCommand(tmp_path).hash_object_subcmd().hash_object(
                    stdin_paths="a-file"  # type: ignore[arg-type]
                )
            assert e.value.exit_code == ERR_DATA_FORMAT_ERR

    def test_str(self):
        git = SimpleGitCommand()
        assert str(git.hash_object_subcmd()).endswith("hash-object")

    def test_writing_property(self, repo_local):
        Path(repo_local, "a-file").write_bytes(b"a-file")
        git = SimpleGitCommand(repo_local)
        hashed = git.hash_object_subcmd().writing().hash_object(Path("a-file"), w=True)
        assert hashed == _sha1_object_hash("blob", b"a-file")

    def test_writing_property_is_self(self, repo_local):
        cmd = SimpleGitCommand(repo_local).writing_hash_object_subcmd()
        assert cmd.writing() is cmd

    def test_cli_simple_git_command(self, tmp_path):
        Path(tmp_path, "a-file").write_bytes(b"a-file")
        git = CLISimpleGitCommand(tmp_path)
        hashed = git.hash_object_subcmd().hash_object(Path(tmp_path, "a-file"))
        assert hashed == _sha1_object_hash("blob", b"a-file")
        cloned = git.clone()
        assert cloned.hash_object_subcmd().hash_object(Path(tmp_path, "a-file")) == hashed

    def test_subcmd_from_git(self, tmp_path):
        git = SimpleGitCommand(tmp_path)
        ho = git.hash_object_subcmd()
        assert ho._subcmd_from_git(git) is not None
        writing = git.writing_hash_object_subcmd()
        assert writing._subcmd_from_git(git) is not None

    def test_args_validator_injection(self, tmp_path):
        git = SimpleGitCommand(tmp_path)
        validator = UtilHashObjectArgsValidator()
        cmd = HashObjectCommandImpl(git, args_validator=validator)
        assert cmd.clone().args_validator() is validator
        writing = WritingHashObjectCommandImpl(tmp_path, git, args_validator=validator)
        assert writing.clone().root_dir == tmp_path
        assert writing.clone().args_validator() is validator
        validator.validate(Path("a.txt"))
        validator.mandate_required_arguments(Path("a.txt"), stdin=None, stdin_paths=None)
        validator.validate_exclusive_args(
            Path("a.txt"),
            path=None,
            no_filters=False,
            stdin=None,
            stdin_paths=None,
        )
        validator.validate_types(
            Path("a.txt"),
            t="blob",
            path=None,
            no_filters=False,
            literally=False,
            stdin=None,
            stdin_paths=None,
            w=False,
        )
        validator._require_path(Path("a.txt"), "file_path")

    def test_cli_builder_helpers(self):
        builder = IndividuallyOverridableHOCAB()
        assert builder.w_arg(True) == ["-w"]
        assert builder.w_arg(False) == []
        assert builder.w_arg(None) == []
        assert builder.type_arg("blob") == ["-t", "blob"]
        assert builder.type_arg(None) == []
        assert builder.path_arg(None) == []
        assert builder.no_filters_arg(True) == ["--no-filters"]
        assert builder.no_filters_arg(False) == []
        assert builder.literally_arg(True) == ["--literally"]
        assert builder.literally_arg(None) == []
        assert builder.stdin_arg(b"x") == ["--stdin"]
        assert builder.stdin_arg(None) == []
        assert builder.stdin_paths_arg([Path("a.txt")]) == ["--stdin-paths"]
        assert builder.stdin_paths_arg(None) == []
        assert builder.file_path_args(Path("a.txt"), Path("b.txt")) == ["a.txt", "b.txt"]
        assert builder.file_path_args(None) == []


class TestConfigSubcmd:
    def test_set_get_list_unset_via_file(self, repo_local, tmp_path):
        git = SimpleGitCommand(repo_local)
        cfg = tmp_path / "gitbolt.config"
        config = git.config_subcmd()
        config.set("gitbolt.test.key", "alpha", file=cfg)
        assert config.get("gitbolt.test.key", file=cfg) == "alpha"
        listed = config.list(file=cfg)
        assert "gitbolt.test.key=alpha" in listed
        config.unset("gitbolt.test.key", file=cfg)
        with pytest.raises(GitCmdException):
            config.get("gitbolt.test.key", file=cfg)

    def test_append_and_get_all(self, repo_local, tmp_path):
        git = SimpleGitCommand(repo_local)
        cfg = tmp_path / "gitbolt.config"
        config = git.config_subcmd()
        config.set("gitbolt.test.proxy", "first", file=cfg)
        config.set("gitbolt.test.proxy", "second", file=cfg, append=True)
        values = config.get("gitbolt.test.proxy", file=cfg, all=True)
        assert "first" in values
        assert "second" in values
        last = config.get("gitbolt.test.proxy", file=cfg)
        assert last == "second"

    def test_type_bool(self, repo_local, tmp_path):
        git = SimpleGitCommand(repo_local)
        cfg = tmp_path / "gitbolt.config"
        config = git.config_subcmd()
        config.set("gitbolt.test.flag", "yes", file=cfg, type="bool")
        assert config.get("gitbolt.test.flag", file=cfg, type="bool") == "true"

    def test_default(self, repo_local, tmp_path):
        git = SimpleGitCommand(repo_local)
        cfg = tmp_path / "gitbolt.config"
        cfg.write_text("", encoding="utf-8")
        got = git.config_subcmd().get("gitbolt.missing.key", file=cfg, default="fallback")
        assert got == "fallback"

    def test_rename_and_remove_section(self, repo_local, tmp_path):
        git = SimpleGitCommand(repo_local)
        cfg = tmp_path / "gitbolt.config"
        config = git.config_subcmd()
        config.set("section.key", "v", file=cfg)
        config.rename_section("section", "other", file=cfg)
        assert config.get("other.key", file=cfg) == "v"
        with pytest.raises(GitCmdException):
            config.get("section.key", file=cfg)
        config.remove_section("other", file=cfg)
        with pytest.raises(GitCmdException):
            config.get("other.key", file=cfg)

    def test_file_options_exclusive(self, repo_local):
        git = SimpleGitCommand(repo_local)
        with pytest.raises(GitExitingException) as e:
            git.config_subcmd().get("core.filemode", system=True, global_=True)
        assert e.value.exit_code == ERR_INVALID_USAGE

    def test_name_required(self, repo_local):
        git = SimpleGitCommand(repo_local)
        with pytest.raises(GitExitingException) as e:
            git.config_subcmd().get("")
        assert e.value.exit_code == ERR_INVALID_USAGE

    def test_does_not_write_user_or_repo_config(self, repo_local, tmp_path):
        git = SimpleGitCommand(repo_local)
        cfg = tmp_path / "gitbolt.config"
        repo_config = Path(repo_local, ".git", "config")
        before = repo_config.read_text(encoding="utf-8")
        git.config_subcmd().set("gitbolt.isolated.key", "only-file", file=cfg)
        assert repo_config.read_text(encoding="utf-8") == before
        assert git.config_subcmd().get("gitbolt.isolated.key", file=cfg) == "only-file"

    def test_str(self):
        git = SimpleGitCommand()
        assert str(git.config_subcmd()).endswith("config")

    def test_cli_simple_git_command(self, repo_local, tmp_path):
        git = CLISimpleGitCommand(repo_local)
        cfg = tmp_path / "gitbolt.config"
        git.config_subcmd().set("gitbolt.cli.key", "cli", file=cfg)
        cloned = git.clone()
        assert cloned.config_subcmd().get("gitbolt.cli.key", file=cfg) == "cli"

    def test_subcmd_from_git(self, repo_local):
        git = SimpleGitCommand(repo_local)
        cmd = git.config_subcmd()
        assert cmd._subcmd_from_git(git) is not None

    def test_args_validator_injection(self, repo_local):
        git = SimpleGitCommand(repo_local)
        validator = UtilConfigArgsValidator()
        cmd = ConfigCommandImpl(repo_local, git, args_validator=validator)
        assert cmd.clone().args_validator() is validator

    def test_cli_builder_helpers(self, tmp_path):
        builder = IndividuallyOverridableCCAB()
        cfg = tmp_path / "cfg"
        assert builder.true_flag(True, "--all") == ["--all"]
        assert builder.true_flag(False, "--all") == []
        assert builder.file_option_args(
            system=False, global_=False, local=False, worktree=False, file=None, blob=None
        ) == []
        assert builder.file_option_args(
            system=False, global_=True, local=False, worktree=False, file=None, blob=None
        ) == ["--global"]
        assert builder.file_option_args(
            system=False, global_=False, local=False, worktree=False, file=cfg, blob=None
        ) == ["--file", str(cfg)]
        assert builder.includes_args(includes=True, no_includes=False) == ["--includes"]
        assert builder.type_args(type="bool", no_type=False) == ["--type=bool"]
        assert builder.type_args(type="bool", no_type=True) == ["--type=bool", "--no-type"]
        assert builder.includes_args(includes=False, no_includes=True) == ["--no-includes"]
        assert builder.includes_args(includes=False, no_includes=False) == []
        assert builder.file_option_args(
            system=True, global_=False, local=False, worktree=False, file=None, blob=None
        ) == ["--system"]
        assert builder.file_option_args(
            system=False, global_=False, local=True, worktree=False, file=None, blob=None
        ) == ["--local"]
        assert builder.file_option_args(
            system=False, global_=False, local=False, worktree=True, file=None, blob=None
        ) == ["--worktree"]
        assert builder.file_option_args(
            system=False, global_=False, local=False, worktree=False, file=None, blob="HEAD:path"
        ) == ["--blob", "HEAD:path"]
        assert builder.value_match_args(
            value="old", no_value=False, fixed_value=True
        ) == ["--value=old", "--fixed-value"]
        assert builder.value_match_args(
            value=None, no_value=True, fixed_value=False
        ) == ["--no-value"]
        assert builder.build_list(
            local=True, includes=True, type="int", show_origin=True, show_scope=True
        ) == [
            "config",
            "list",
            "--local",
            "--includes",
            "--type=int",
            "--show-origin",
            "--show-scope",
        ]
        assert builder.build_get(
            "core.gitproxy",
            regexp=True,
            value="ssh",
            url="https://example.com",
            name_only=True,
            no_show_names=True,
            show_origin=True,
            show_scope=True,
            z=True,
        ) == [
            "config",
            "get",
            "--regexp",
            "--value=ssh",
            "--url=https://example.com",
            "--name-only",
            "--no-show-names",
            "--show-origin",
            "--show-scope",
            "-z",
            "core.gitproxy",
        ]
        assert builder.build_set(
            "core.filemode",
            "true",
            type="bool",
            all=True,
            comment="why",
            value_pattern="false",
            fixed_value=True,
        ) == [
            "config",
            "set",
            "--type=bool",
            "--all",
            "--value=false",
            "--fixed-value",
            "--comment",
            "why",
            "core.filemode",
            "true",
        ]
        assert builder.build_unset("core.gitproxy", value="ssh", fixed_value=True) == [
            "config",
            "unset",
            "--value=ssh",
            "--fixed-value",
            "core.gitproxy",
        ]
        assert builder.build_rename_section("old", "new", local=True) == [
            "config",
            "rename-section",
            "--local",
            "old",
            "new",
        ]
        assert builder.build_remove_section("section", local=True) == [
            "config",
            "remove-section",
            "--local",
            "section",
        ]

    def test_config_stdout_strips_crlf_but_keeps_nul(self):
        assert config_stdout("true\n") == "true"
        assert config_stdout("true\r\n") == "true"
        assert config_stdout(" spaced ") == " spaced "
        assert config_stdout("keep\0", z=True) == "keep\0"

    def test_validator_error_branches(self):
        v = UtilConfigArgsValidator()
        with pytest.raises(GitExitingException) as e:
            v.validate_list(includes=True, no_includes=True)
        assert e.value.exit_code == ERR_INVALID_USAGE
        with pytest.raises(GitExitingException) as e:
            v.validate_get("core.filemode", show_names=True, no_show_names=True)
        assert e.value.exit_code == ERR_INVALID_USAGE
        with pytest.raises(GitExitingException) as e:
            v.validate_get("core.filemode", type="not-a-type")  # type: ignore[arg-type]
        assert e.value.exit_code == ERR_INVALID_USAGE
        with pytest.raises(GitExitingException) as e:
            v.validate_list(no_type=True)
        assert e.value.exit_code == ERR_INVALID_USAGE
        with pytest.raises(GitExitingException) as e:
            v.validate_list(blob="")
        assert e.value.exit_code == ERR_INVALID_USAGE
        with pytest.raises(GitExitingException) as e:
            v._validate_file_options(
                system=False,
                global_=False,
                local=False,
                worktree=False,
                file=None,
                blob="HEAD:path",
                allow_blob=False,
            )
        assert e.value.exit_code == ERR_INVALID_USAGE
        with pytest.raises(GitExitingException) as e:
            v.validate_list(file="cfg")  # type: ignore[arg-type]
        assert e.value.exit_code == ERR_DATA_FORMAT_ERR
        with pytest.raises(GitExitingException) as e:
            v.validate_get("core.gitproxy", value="ssh", no_value=True)
        assert e.value.exit_code == ERR_INVALID_USAGE
        with pytest.raises(GitExitingException) as e:
            v.validate_unset("core.gitproxy", fixed_value=True)
        assert e.value.exit_code == ERR_INVALID_USAGE
        with pytest.raises(GitExitingException) as e:
            v.validate_set("core.filemode", "true", comment="line\nfeed")
        assert e.value.exit_code == ERR_INVALID_USAGE
        with pytest.raises(GitExitingException) as e:
            v.validate_rename_section("", "other")
        assert e.value.exit_code == ERR_INVALID_USAGE
        v.validate_list(type="bool", no_type=True)
        v.validate_get("core.filemode", default="x", url="https://example.com")
        v.validate_unset("core.gitproxy", no_value=True, fixed_value=True)

    def test_list_name_only_and_comment(self, repo_local, tmp_path):
        git = SimpleGitCommand(repo_local)
        cfg = tmp_path / "gitbolt.config"
        config = git.config_subcmd()
        config.set("gitbolt.test.commented", "v", file=cfg, comment="note")
        names = config.list(file=cfg, name_only=True)
        assert "gitbolt.test.commented" in names
        config.unset("gitbolt.test.commented", file=cfg, all=True)

    def test_get_regexp_and_z(self, repo_local, tmp_path):
        git = SimpleGitCommand(repo_local)
        cfg = tmp_path / "gitbolt.config"
        config = git.config_subcmd()
        config.set("gitbolt.re.one", "a", file=cfg)
        config.set("gitbolt.re.two", "b", file=cfg)
        listed = config.get("gitbolt.re.", file=cfg, regexp=True, all=True)
        assert "a" in listed
        assert "b" in listed
        z_val = config.get("gitbolt.re.one", file=cfg, z=True)
        assert "a" in z_val


@pytest.mark.parametrize(
    "subcmd",
    [
        "add_subcmd",
        "version_subcmd",
        "ls_tree_subcmd",
        "hash_object_subcmd",
        "writing_hash_object_subcmd",
        "config_subcmd",
        "subcmd_unchecked",
    ],
)
class TestSubcommandsPersistence:
    def test_envs_set_remain_set(self, repo_local, subcmd):
        git = SimpleGitCommand(repo_local)
        git = git.git_envs_override(GIT_TRACE=True).git_envs_override(
            GIT_AUTHOR_NAME="ss", GIT_COMMITTER_NAME="sos"
        )
        git = git.git_envs_override(GIT_SSH_COMMAND="ssh-l")
        _subcmd = getattr(git, subcmd)
        assert (
            dict(
                GIT_TRACE="True",
                GIT_AUTHOR_NAME="ss",
                GIT_COMMITTER_NAME="sos",
                GIT_SSH_COMMAND="ssh-l",
            )
            == _subcmd().git.build_git_envs()
        )

    def test_opts_set_remain_set(self, repo_local, subcmd):
        git = SimpleGitCommand(repo_local)
        git = git.git_opts_override(git_dir=repo_local).git_opts_override(
            no_pager=True, icase_pathspecs=True
        )
        git = git.git_opts_override(c={"foo": True, "foo.bar": 10})
        _subcmd = getattr(git, subcmd)
        assert {
            "c": {"foo": True, "foo.bar": 10},
            "git_dir": repo_local,
            "icase_pathspecs": True,
            "no_pager": True,
        } == _subcmd().git._main_cmd_opts

    def test_opts_and_envs_intermixed_remain_set(self, repo_local, subcmd):
        git = SimpleGitCommand(repo_local)
        git = git.git_envs_override(GIT_TRACE=True).git_envs_override(
            GIT_AUTHOR_NAME="ss", GIT_COMMITTER_NAME="sos"
        )
        git = (
            git.git_opts_override(git_dir=repo_local)
            .git_opts_override(no_pager=True, icase_pathspecs=True)
            .git_envs_override(GIT_SSH_COMMAND="ssh-l")
            .git_opts_override(c={"foo": True, "foo.bar": 10})
        )
        _subcmd = getattr(git, subcmd)
        assert {
            "c": {"foo": True, "foo.bar": 10},
            "git_dir": repo_local,
            "icase_pathspecs": True,
            "no_pager": True,
        } == _subcmd().git._main_cmd_opts

        assert (
            dict(
                GIT_TRACE="True",
                GIT_AUTHOR_NAME="ss",
                GIT_COMMITTER_NAME="sos",
                GIT_SSH_COMMAND="ssh-l",
            )
            == _subcmd().git.build_git_envs()
        )
        assert {
            "c": {"foo": True, "foo.bar": 10},
            "git_dir": repo_local,
            "icase_pathspecs": True,
            "no_pager": True,
        } == _subcmd().git._main_cmd_opts


# TODO: write exhaustive tests for unchecked subcmd


class TestUncheckedSubcmd:
    class TestCheck:
        """
        Test different combination of the ``check`` kwarg. All of these ``git log`` commands fails because repo has no
        commits yet.
        """

        def test_fails_when_no_check_supplied(self, repo_local):
            git = SimpleGitCommand(repo_local)
            with pytest.raises(
                GitCmdException,
                match="fatal: your current branch 'master' does not have any commits yet",
            ):
                git.subcmd_unchecked().run(["log"])

        def test_fails_on_check_true(self, repo_local):
            git = SimpleGitCommand(repo_local)
            with pytest.raises(
                GitCmdException,
                match="fatal: your current branch 'master' does not have any commits yet",
            ):
                git.subcmd_unchecked().run(["log"], check=True)

        def test_no_fail_on_check_false(self, repo_local):
            git = SimpleGitCommand(repo_local)
            git.subcmd_unchecked().run(["log"], check=False)

    class TestCaptureOutput:
        """
        Test different combinations of capture_output kwarg
        """

        @classmethod
        def _prepare_repo(cls, git: SimpleGitCommand):
            git.subcmd_unchecked().run(
                ["commit", "--allow-empty", "-m", "initial commit"]
            )

        def test_captures_output_when_no_capture_output_supplied(self, repo_local):
            git = SimpleGitCommand(repo_local).git_envs_override(
                GIT_AUTHOR_NAME="ss",
                GIT_AUTHOR_EMAIL="ss@ss.ss",
                GIT_COMMITTER_NAME="ss",
                GIT_COMMITTER_EMAIL="ss@ss.ss",
            )
            TestUncheckedSubcmd.TestCaptureOutput._prepare_repo(git)
            op = git.subcmd_unchecked().run(["log"]).stdout.strip()
            assert b"initial commit" in op

        def test_captures_output_when_capture_output_true(self, repo_local):
            git = SimpleGitCommand(repo_local).git_envs_override(
                GIT_AUTHOR_NAME="ss",
                GIT_AUTHOR_EMAIL="ss@ss.ss",
                GIT_COMMITTER_NAME="ss",
                GIT_COMMITTER_EMAIL="ss@ss.ss",
            )
            TestUncheckedSubcmd.TestCaptureOutput._prepare_repo(git)
            op = git.subcmd_unchecked().run(["log"], capture_output=True).stdout.strip()
            assert b"initial commit" in op

        def test_no_output_captured_on_capture_output_false(self, repo_local):
            git = SimpleGitCommand(repo_local).git_envs_override(
                GIT_AUTHOR_NAME="ss",
                GIT_AUTHOR_EMAIL="ss@ss.ss",
                GIT_COMMITTER_NAME="ss",
                GIT_COMMITTER_EMAIL="ss@ss.ss",
            )
            TestUncheckedSubcmd.TestCaptureOutput._prepare_repo(git)
            assert (
                git.subcmd_unchecked().run(["log"], capture_output=False).stdout is None
            )


class TestGitSession:
    """
    Test the long-running ``GitSession``.
    """

    class TestSessionObtained:
        """
        Test the properties of an obtained ``GitSession``.
        """

        def test_session_in_ctx_mgr(self):
            """
            Obtain a session directly in the context manager.
            """
            git = gitbolt.get_git_command()
            with git.session(mktree=["mktree"]) as ses:
                assert ses.started
                assert ses.active
                assert not ses.done

        def test_session_after_ctx_mgr(self):
            """
            Obtain a session directly in the context manager.
            """
            git = gitbolt.get_git_command()
            with git.session(mktree=["mktree", "--batch"]) as ses:
                pass
            assert ses.started
            assert not ses.active
            assert ses.done

        class TestStarted:
            """
            Test ``started`` state of ``GitSession`` started in and after its context manager.
            """

            def test_not_started_initially(self):
                git = gitbolt.get_git_command()
                session = git.session(cat_file=["cat-file", "--batch"])
                assert not session.started

            def test_started_in_ctxmgr(self):
                git = gitbolt.get_git_command()
                session = git.session(cat_file=["cat-file", "--batch"])
                with session:
                    assert session.started

            def test_started_after_ctxmgr(self):
                git = gitbolt.get_git_command()
                session = git.session(cat_file=["cat-file", "--batch"])
                with session:
                    pass
                assert session.started

        class TestActive:
            """
            Test ``active`` state of ``GitSession`` started in and after its context manager.
            """

            def test_not_active_initially(self):
                git = gitbolt.get_git_command()
                session = git.session(cat_file=["cat-file", "--batch"])
                assert not session.active

            def test_active_in_ctxmgr(self):
                git = gitbolt.get_git_command()
                session = git.session(cat_file=["cat-file", "--batch"])
                with session:
                    assert session.active

            def test_not_active_after_ctxmgr(self):
                git = gitbolt.get_git_command()
                session = git.session(cat_file=["cat-file", "--batch"])
                with session:
                    pass
                assert not session.active

        class TestDone:
            """
            Test ``done`` state of ``GitSession`` started in and after its context manager.
            """

            def test_not_done_initially(self):
                git = gitbolt.get_git_command()
                session = git.session(cat_file=["cat-file", "--batch"])
                assert not session.done

            def test_not_done_in_ctxmgr(self):
                git = gitbolt.get_git_command()
                session = git.session(cat_file=["cat-file", "--batch"])
                with session:
                    assert not session.done

            def test_done_after_ctxmgr(self):
                git = gitbolt.get_git_command()
                session = git.session(cat_file=["cat-file", "--batch"])
                with session:
                    pass
                assert session.done

    class TestMultiCommand:
        """
        Test multiple commands behavior in one git session.
        """

        def test_multi_commands_run(self):
            """
            Multiple commands run without failure.
            """
            git = gitbolt.get_git_command()
            with git.session(cat_file=["cat-file", "--batch"], ls_tree=["ls-tree", "HEAD"]) as ses:
                cat_file_tree_data(ses.commands.cat_file, b"HEAD^{tree}")
                ses.commands.ls_tree.communicate()

        def test_one_wrong_command_does_not_affect_others(self):
            """
            Multiple commands with many wrong command must not affect others.
            """
            git = gitbolt.get_git_command()
            with git.session(
                cat_file=["cat-file", "--batch"],
                cat_file_faulty=["catfile", "HEAD"],
                unknown_git_cmd=["unknown"],
                mktree=["mktree", "--batch"],
            ) as ses:
                cat_file_tree_data(ses.commands.cat_file, b"HEAD^{tree}")
                with pytest.raises(Exception):
                    list(cat_file_tree_data(ses.commands.cat_file_faulty, b"HEAD^{tree}"))

        def test_session_exit_ignores_broken_pipe(self):
            """
            Closing a process that already exited must not fail the session (macOS BrokenPipeError).
            Later processes in the session must still be closed.
            """
            git = gitbolt.get_git_command()
            dead = MagicMock()
            dead.__enter__.return_value = dead
            dead.__exit__.side_effect = BrokenPipeError(32, "Broken pipe")
            live = MagicMock()
            live.__enter__.return_value = live
            live.__exit__.return_value = None
            with GitSession(git, dead=lambda: dead, live=lambda: live):
                pass
            dead.__exit__.assert_called_once()
            live.__exit__.assert_called_once()

        def test_session_exit_ignores_windows_broken_pipe_oserror(self):
            git = gitbolt.get_git_command()
            dead = MagicMock()
            dead.__enter__.return_value = dead
            win_err = OSError("The pipe is being closed")
            win_err.winerror = 232
            dead.__exit__.side_effect = win_err
            with GitSession(git, dead=lambda: dead):
                pass
            dead.__exit__.assert_called_once()

        def test_session_exit_reraises_unexpected_oserror(self):
            git = gitbolt.get_git_command()
            popen = MagicMock()
            popen.__enter__.return_value = popen
            popen.__exit__.side_effect = OSError("unexpected close failure")
            with pytest.raises(OSError, match="unexpected close failure"):
                with GitSession(git, cmd=lambda: popen):
                    pass

    def test_reentrance(self):
        """
        Test all the states of reentrant ``GitSession``.
        """
        git = gitbolt.get_git_command()
        with git.session(
            cat_file=["cat-file", "--batch"],
            mktree=["mktree", "--batch"]
        ) as session:
            assert session.depth == 1
            assert session.started
            assert session.active
            assert not session.done
            with session:
                assert session.depth == 2
                assert session.started
                assert session.active
                assert not session.done
                with session:
                    assert session.depth == 3
                    assert session.started
                    assert session.active
                    assert not session.done
            with session:
                assert session.depth == 2
                assert session.started
                assert session.active
                assert not session.done
            assert session.depth == 1
            assert session.started
            assert session.active
            assert not session.done
            with session:
                assert session.depth == 2
                assert session.started
                assert session.active
                assert not session.done
                with session:
                    assert session.depth == 3
                    assert session.started
                    assert session.active
                    assert not session.done
                    with session:
                        assert session.depth == 4
                        assert session.started
                        assert session.active
                        assert not session.done
        # session ended
        assert session.depth == 0
        assert session.started
        assert not session.active
        assert session.done

    def test_reuse(self):
        git = gitbolt.get_git_command()
        git_session = git.session(cat_file_1=["cat-file", "--batch"],
                                  mktree=["mktree", "--batch"],
                                  cat_file_2=["cat-file", "--batch"])
        with git_session as ses:
            cat_file_commit_content(ses.commands.cat_file_1, b"HEAD")
            assert ses.depth == 1
            assert len(ses.started_commands) == 3
            assert ses.started
            assert ses.active
            assert not ses.done
            with ses:
                cat_file_commit_content(ses.commands.cat_file_2, b"HEAD")
                assert ses.depth == 2
                assert len(ses.started_commands) == 3
                assert ses.started
                assert ses.active
                assert not ses.done
                with git_session as sess1:
                    cat_file_commit_content(sess1.commands.cat_file_2, b"HEAD")
                    assert sess1.depth == 3
                    assert len(sess1.started_commands) == 3
                    assert sess1.started
                    assert sess1.active
                    assert not sess1.done
        # session ended
        assert ses.depth == 0
        assert not len(ses.started_commands)    # no commands are started now
        assert ses.started
        assert not ses.active
        assert ses.done
        assert not ses.is_reused()

        # new session started
        with git_session as ses:
            cat_file_commit_content(ses.commands.cat_file_1, b"HEAD")
            assert ses.depth == 1
            assert len(ses.started_commands) == 3
            assert ses.started
            assert ses.active
            assert not ses.done
            with ses:
                cat_file_commit_content(ses.commands.cat_file_2, b"HEAD")
                assert ses.depth == 2
                assert len(ses.started_commands) == 3
                assert ses.started
                assert ses.active
                assert not ses.done
        # new session ended
        assert ses.depth == 0
        assert not len(ses.started_commands)    # no commands are started now
        assert ses.started
        assert not ses.active
        assert ses.done
        assert ses.is_reused()
        assert ses.times_reused == 1

    def test_commands_accessible_when_session_active(self):
        git = gitbolt.get_git_command()
        with git.session(cat_file=["cat-file", "--batch"]) as ses:
            cat_file_tree_data(ses.commands.cat_file, b"HEAD^{tree}")
            assert ses.active
        assert not ses.active

    def test_commands_accessible_when_session_reentrant_active(self):
        git = gitbolt.get_git_command()
        with git.session(
            cat_file=["cat-file", "--batch"],
            cat_file2=["cat-file", "--batch"]
        ) as ses:
            assert ses.active
            assert ses.started
            assert not ses.done
            with ses:
                cat_file_tree_data(ses.commands.cat_file2, b"HEAD^{tree}")
                assert ses.active
            assert ses.active
        assert not ses.active

    def test_commands_inaccessible_when_session_inactive(self):
        git = gitbolt.get_git_command()
        with git.session(cat_file=["cat-file", "--batch"]) as ses:
            cat_file_tree_data(ses.commands.cat_file, b"HEAD^{tree}")
            assert ses.active
        assert not ses.active
        with pytest.raises(RuntimeError, match="GitSession not active"):
            cat_file_tree_data(ses.commands.cat_file, b"HEAD^{tree}")
        assert ses.done
        assert ses.depth == 0

@pytest.mark.parametrize("git_fact", [SimpleGitCommand, CLISimpleGitCommand])
def test_list_worktree(git_fact, repo_local):
    """
    - Creates, lists and removes a worktree.
    - Verifies that the user is warned of worktree usage.
    """
    git = git_fact(repo_local)
    ident_git = git.git_envs_override(
        GIT_AUTHOR_NAME="ss",
        GIT_AUTHOR_EMAIL="ss@ss.ss",
        GIT_COMMITTER_NAME="ss",
        GIT_COMMITTER_EMAIL="ss@ss.ss",
    )
    # create empty commit on master
    ident_git.subcmd_unchecked().run(
        ["commit", "-m", "initial empty commit", "--allow-empty"]
    )
    # create and switch to new branch nb
    git.subcmd_unchecked().run(["switch", "-c", "nb"])
    # create empty commit on nb
    ident_git.subcmd_unchecked().run(
        ["commit", "-m", "initial empty commit", "--allow-empty"]
    )
    # switch back to master
    git.subcmd_unchecked().run(["switch", "-"])
    with pytest.warns(match="Worktree implementations are not stable. Use subcmd_unchecked instead."):
        git.worktree_subcmd().add_subcmd().add(Path(".git", ".nb-worktree"), "nb", checkout=False)
        worktree_str = git.worktree_subcmd().list_subcmd().list()
        assert ".git/.nb-worktree" in  worktree_str
        assert " [master]" in worktree_str
        git.worktree_subcmd().remove_subcmd().remove(Path(".git", ".nb-worktree"), force=True)


@pytest.mark.parametrize("new_branch_kwarg", ["new_branch", "new_branch_force"])
@pytest.mark.parametrize("git_fact", [SimpleGitCommand, CLISimpleGitCommand])
def test_add_worktree_on_new_branch(git_fact, new_branch_kwarg, repo_local):
    """
    - Adds a worktree on a new branch started at a commit-ish.
    - Verifies the branch is created with the given name, at that commit-ish, and checked out in the worktree.
    """
    git = git_fact(repo_local)
    ident_git = git.git_envs_override(
        GIT_AUTHOR_NAME="ss",
        GIT_AUTHOR_EMAIL="ss@ss.ss",
        GIT_COMMITTER_NAME="ss",
        GIT_COMMITTER_EMAIL="ss@ss.ss",
    )
    ident_git.subcmd_unchecked().run(["commit", "-m", "first", "--allow-empty"])
    first = git.subcmd_unchecked().run(["rev-parse", "HEAD"], text=True).stdout.strip()
    ident_git.subcmd_unchecked().run(["commit", "-m", "second", "--allow-empty"])
    worktree = Path(".git", ".feat-worktree")
    with pytest.warns(match="Worktree implementations are not stable. Use subcmd_unchecked instead."):
        git.worktree_subcmd().add_subcmd().add(worktree, first, **{new_branch_kwarg: "feat"})
        assert git.subcmd_unchecked().run(["rev-parse", "feat"], text=True).stdout.strip() == first
        assert " [feat]" in git.worktree_subcmd().list_subcmd().list()
        git.worktree_subcmd().remove_subcmd().remove(worktree, force=True)

#!/usr/bin/env python3
# coding=utf-8

"""
Tests for ``Git.props`` of the subprocess ``Git``: what it reads back from the command line and env vars git gets.
"""

from pathlib import Path
from typing import Any

import pytest
from vt.utils.commons.commons.core_py import UNSET
from vt.utils.errors.error_specs import ERR_INVALID_USAGE

import gitbolt
from gitbolt.exceptions import GitUnreadablePropsException
from gitbolt.subprocess.impl.simple import CLISimpleGitCommand, SimpleGitCommand
from gitbolt.subprocess.utils.main_cmd import parse_git_main_read_opts


class TestOptsGiveBackTheOverrides:
    def test_no_overrides_give_nothing(self):
        assert SimpleGitCommand().props.opts == {}

    def test_an_override(self):
        git = SimpleGitCommand().git_opts_override(
            no_pager=True, c={"user.name": "Alice"}
        )
        assert git.props.opts == {"no_pager": True, "c": {"user.name": "Alice"}}

    def test_a_later_override_wins(self):
        git = SimpleGitCommand().git_opts_override(
            namespace="a", c={"user.name": "Alice"}
        )
        git = git.git_opts_override(namespace="b")
        assert git.props.opts == {"namespace": "b", "c": {"user.name": "Alice"}}

    def test_values_come_back_as_parsed(self):
        git = SimpleGitCommand().git_opts_override(
            C=[Path("a")],
            git_dir=Path("x.git"),
            exec_path=Path("core"),
            c={"a.b": True, "c.d": False},
        )
        assert git.props.opts == {
            "C": [Path("a")],
            "git_dir": Path("x.git"),
            "exec_path": Path("core"),
            "c": {"a.b": True, "c.d": ""},
        }

    def test_changing_them_changes_nothing(self):
        git = SimpleGitCommand().git_opts_override(c={"user.name": "Alice"})
        git.props.opts["c"]["user.name"] = "Bob"
        assert git.props.opts == {"c": {"user.name": "Alice"}}
        assert git.build_main_cmd_args() == ["-c", "user.name=Alice"]


class TestEnvsGiveBackTheOverrides:
    def test_no_overrides_give_nothing(self):
        assert SimpleGitCommand().props.envs == {}

    def test_overrides_come_back_with_their_declared_types(self):
        git = SimpleGitCommand().git_envs_override(
            GIT_DIR=Path("x.git"), GIT_AUTHOR_NAME="Alice", GIT_TRACE=True
        )
        assert git.props.envs == {
            "GIT_DIR": Path("x.git"),
            "GIT_AUTHOR_NAME": "Alice",
            "GIT_TRACE": True,
        }

    def test_raw_envs_come_back_with_their_declared_types(self):
        git = CLISimpleGitCommand(
            envs={"GIT_DIR": "x.git", "GIT_TRACE": "1", "http_proxy": "http://proxy"}
        )
        assert git.props.envs == {
            "GIT_DIR": Path("x.git"),
            "GIT_TRACE": 1,
            "HTTP_PROXY": "http://proxy",
        }

    def test_raw_envs_outside_git_env_vars_are_left_out(self):
        git = CLISimpleGitCommand(
            envs={"PATH": "bin", "LANG": "C", "GIT_EDITOR": "vim"}
        )
        assert git.props.envs == {"GIT_EDITOR": "vim"}

    def test_unset_overrides_are_left_out(self):
        git = (
            SimpleGitCommand()
            .git_envs_override(GIT_EDITOR="vim")
            .git_envs_override(GIT_EDITOR=UNSET)
        )
        assert git.props.envs == {}


class TestRawSettingsStay:
    """
    D1: a structured override can't remove an option or env var given as raw text, as it isn't removed from what git
    gets either.
    """

    @pytest.mark.parametrize("prefer_cli", [True, False])
    def test_an_unset_config_keeps_the_raw_one(self, prefer_cli: bool):
        git = CLISimpleGitCommand(
            opts=["-c", "a.b=1"], prefer_cli=prefer_cli
        ).git_opts_override(c={"a.b": UNSET})
        assert git.props.opts == {"c": {"a.b": "1"}}

    @pytest.mark.parametrize("prefer_cli", [True, False])
    def test_a_false_flag_keeps_the_raw_one(self, prefer_cli: bool):
        git = CLISimpleGitCommand(
            opts=["--bare"], prefer_cli=prefer_cli
        ).git_opts_override(bare=False)
        assert git.props.opts == {"bare": True}

    @pytest.mark.parametrize("prefer_cli", [True, False])
    def test_an_unset_env_var_keeps_the_raw_one(self, prefer_cli: bool):
        git = CLISimpleGitCommand(
            envs={"GIT_TRACE": "1"}, prefer_cli=prefer_cli
        ).git_envs_override(GIT_TRACE=UNSET)
        assert git.props.envs == {"GIT_TRACE": 1}

    @pytest.mark.parametrize("prefer_cli, expected", [(True, "1"), (False, "2")])
    def test_the_side_given_last_wins_a_config(self, prefer_cli: bool, expected: str):
        git = CLISimpleGitCommand(
            opts=["-c", "a.b=1"], prefer_cli=prefer_cli
        ).git_opts_override(c={"a.b": "2"})
        assert git.props.opts == {"c": {"a.b": expected}}

    @pytest.mark.parametrize("prefer_cli, expected", [(True, "vi"), (False, "vim")])
    def test_the_side_given_last_wins_an_env_var(self, prefer_cli: bool, expected: str):
        git = CLISimpleGitCommand(
            envs={"GIT_EDITOR": "vi"}, prefer_cli=prefer_cli
        ).git_envs_override(GIT_EDITOR="vim")
        assert git.props.envs == {"GIT_EDITOR": expected}


class TestPagerSwitches:
    """
    ``-p`` and ``-P`` are both kept, as given, and the side given last comes last in ``opts_in_order()``.
    """

    @pytest.mark.parametrize(
        "raw, override, prefer_cli, in_order",
        [
            (
                ["-P"],
                {"paginate": True},
                False,
                [{"no_pager": True}, {"paginate": True}],
            ),
            (
                ["-P"],
                {"paginate": True},
                True,
                [{"paginate": True}, {"no_pager": True}],
            ),
            (
                ["-p"],
                {"no_pager": True},
                False,
                [{"paginate": True}, {"no_pager": True}],
            ),
            (
                ["-p"],
                {"no_pager": True},
                True,
                [{"no_pager": True}, {"paginate": True}],
            ),
        ],
    )
    def test_both_are_kept_and_the_side_given_last_comes_last(
        self, raw: list[str], override: Any, prefer_cli: bool, in_order: Any
    ):
        git = CLISimpleGitCommand(opts=raw, prefer_cli=prefer_cli).git_opts_override(
            **override
        )
        assert git.props.opts == {"paginate": True, "no_pager": True}
        assert git.props.opts_in_order() == in_order


class TestOptsAreWhatGitIsGiven:
    def test_a_false_flag(self):
        """
        #31: a ``False`` flag gives git nothing.
        """
        assert SimpleGitCommand().git_opts_override(
            bare=False, no_pager=True
        ).props.opts == {"no_pager": True}

    def test_a_false_env_var_stays(self):
        """
        #31: unlike a flag, a ``False`` env var is given to git.
        """
        git = SimpleGitCommand().git_envs_override(GIT_NO_REPLACE_OBJECTS=False)
        assert git.props.envs == {"GIT_NO_REPLACE_OBJECTS": False}

    def test_list_cmds_comes_back(self):
        assert SimpleGitCommand().git_opts_override(
            list_cmds=["main", "others"]
        ).props.opts == {"list_cmds": ["main", "others"]}

    def test_raw_list_cmds_comes_back(self):
        assert CLISimpleGitCommand(opts=["--list-cmds=main,others"]).props.opts == {
            "list_cmds": ["main", "others"]
        }

    def test_options_after_list_cmds_are_read_too(self):
        """
        What git makes of the options after ``--list-cmds`` is left to git: they are given to it, so they are read.
        """
        git = CLISimpleGitCommand(
            opts=["--no-pager", "--list-cmds=main", "--bare", "-C", "a"]
        )
        assert git.props.opts == {
            "no_pager": True,
            "list_cmds": ["main"],
            "bare": True,
            "C": [Path("a")],
        }
        assert git.props.effective_dir == git.root_dir / "a"

    def test_options_an_override_cant_set_are_read(self):
        git = CLISimpleGitCommand(
            opts=["--shallow-file", "f", "--no-literal-pathspecs", "--exec-path"]
        )
        assert git.props.opts == {
            "shallow_file": Path("f"),
            "no_literal_pathspecs": True,
            "get_exec_path": True,
        }


class TestEffectiveDir:
    def test_no_cap_c_is_the_root_dir(self, tmp_path: Path):
        assert SimpleGitCommand(tmp_path).props.effective_dir == tmp_path

    def test_each_cap_c_moves_on(self, tmp_path: Path):
        git = SimpleGitCommand(tmp_path).git_opts_override(
            C=[Path("a"), Path(""), Path("b")]
        )
        assert git.props.effective_dir == tmp_path / "a" / "b"

    def test_an_absolute_cap_c_starts_again(self, tmp_path: Path):
        git = SimpleGitCommand(Path("elsewhere")).git_opts_override(
            C=[Path("a"), tmp_path, Path("b")]
        )
        assert git.props.effective_dir == tmp_path / "b"

    def test_a_config_value_is_not_a_cap_c(self, tmp_path: Path):
        """
        #30: the ``-C`` after ``-c`` is the config key, not a ``-C`` option.
        """
        git = CLISimpleGitCommand(tmp_path, opts=["-c", "-C", "-C", "x"])
        assert git.props.opts == {"c": {"-C": True}, "C": [Path("x")]}
        assert git.props.effective_dir == tmp_path / "x"

    @pytest.mark.parametrize(
        "prefer_cli, expected", [(True, "raw"), (False, "structured")]
    )
    def test_only_the_preferred_side_cap_c_counts(
        self, tmp_path: Path, prefer_cli: bool, expected: str
    ):
        git = CLISimpleGitCommand(tmp_path, opts=["-C", "raw"], prefer_cli=prefer_cli)
        git = git.git_opts_override(C=[Path("structured")])
        assert git.props.effective_dir == tmp_path / expected

    def test_a_relative_root_dir_stays_relative(self):
        assert SimpleGitCommand(Path("rel")).git_opts_override(
            C=[Path("x")]
        ).props.effective_dir == Path("rel", "x")

    def test_the_default_root_dir_is_where_the_git_was_made(
        self, tmp_path: Path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        git = gitbolt.get_git_command(opts=["-C", "a"])
        monkeypatch.chdir(tmp_path.parent)
        assert git.props.effective_dir == tmp_path / "a"

    def test_is_where_git_works(self, repo_local: Path):
        (repo_local / "sub" / "inner").mkdir(parents=True)
        git = SimpleGitCommand(repo_local).git_opts_override(
            C=[Path("sub"), Path(""), Path("inner")]
        )
        prefix = (
            git.subcmd_unchecked()
            .run(["rev-parse", "--show-prefix"], text=True)
            .stdout.strip()
        )
        assert git.props.effective_dir == repo_local / prefix

    def test_an_absolute_cap_c_is_where_git_starts_again(
        self, tmp_path: Path, repo_local: Path
    ):
        """
        git changes into each ``-C`` in turn, and an absolute one starts again from there. The first ``-C`` leads
        outside the repository, so ``rev-parse`` works only if git follows the absolute one.
        """
        (tmp_path / "outside").mkdir()
        (repo_local / "sub" / "inner").mkdir(parents=True)
        git = SimpleGitCommand(tmp_path).git_opts_override(
            C=[Path("outside"), repo_local / "sub", Path("inner")]
        )
        prefix = (
            git.subcmd_unchecked()
            .run(["rev-parse", "--show-prefix"], text=True)
            .stdout.strip()
        )
        assert prefix == "sub/inner/"
        assert git.props.effective_dir == repo_local / prefix


class TestDerivedRepositorySettingsAreWhatGitUses:
    """
    The derived repository settings agree with what git itself reports, with real repositories.
    """

    @staticmethod
    def _rev_parse(git: SimpleGitCommand, arg: str) -> str:
        return git.subcmd_unchecked().run(["rev-parse", arg], text=True).stdout.strip()

    def test_git_finds_the_repository_when_nothing_sets_it(self, repo_local: Path):
        git = SimpleGitCommand(repo_local)
        assert git.props.git_dir is None
        assert git.props.work_tree is None
        assert git.props.bare is None
        assert self._rev_parse(git, "--is-bare-repository") == "false"

    def test_a_relative_git_dir_option_is_from_where_git_ends_up(
        self, repo_local: Path
    ):
        (repo_local / "sub").mkdir()
        git = SimpleGitCommand(repo_local).git_opts_override(
            C=[Path("sub")], git_dir=Path("..", ".git")
        )
        assert git.props.git_dir is not None
        assert Path(self._rev_parse(git, "--absolute-git-dir")).resolve() == (
            git.props.git_dir.resolve()
        )

    def test_a_relative_git_dir_env_var_is_from_where_git_ends_up(
        self, repo_local: Path
    ):
        git = SimpleGitCommand(repo_local.parent).git_opts_override(
            C=[Path(repo_local.name)]
        )
        git = git.git_envs_override(GIT_DIR=Path(".git"))
        assert git.props.git_dir is not None
        assert Path(self._rev_parse(git, "--absolute-git-dir")).resolve() == (
            git.props.git_dir.resolve()
        )

    def test_bare_uses_the_dir_git_is_in(self, repo_remote: Path):
        git = SimpleGitCommand(repo_remote.parent).git_opts_override(
            C=[Path(repo_remote.name)], bare=True
        )
        assert git.props.bare is True
        assert git.props.git_dir is not None
        assert self._rev_parse(git, "--is-bare-repository") == "true"
        assert Path(self._rev_parse(git, "--absolute-git-dir")).resolve() == (
            git.props.git_dir.resolve()
        )

    def test_the_work_tree_is_the_top_level(self, repo_local: Path):
        (repo_local / "sub").mkdir()
        git = SimpleGitCommand(repo_local).git_opts_override(
            C=[Path("sub")], git_dir=Path("..", ".git"), work_tree=Path("..")
        )
        assert git.props.work_tree is not None
        assert Path(self._rev_parse(git, "--show-toplevel")).resolve() == (
            git.props.work_tree.resolve()
        )


class TestThePagerIsWhatGitUses:
    """
    ``pager`` agrees with ``git var GIT_PAGER``, which tells the pager command git would run.
    """

    @staticmethod
    def _git_var_pager(git: SimpleGitCommand) -> str:
        return (
            git.subcmd_unchecked().run(["var", "GIT_PAGER"], text=True).stdout.strip()
        )

    def test_git_pager(self, repo_local: Path):
        git = SimpleGitCommand(repo_local).git_envs_override(GIT_PAGER="my-pager")
        assert git.props.pager == "my-pager"
        assert self._git_var_pager(git) == git.props.pager

    def test_core_pager(self, repo_local: Path, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.delenv("GIT_PAGER", raising=False)
        git = SimpleGitCommand(repo_local).git_opts_override(
            c={"core.pager": "my-config-pager"}
        )
        assert git.props.pager == "my-config-pager"
        assert self._git_var_pager(git) == git.props.pager

    def test_git_pager_wins_over_core_pager(self, repo_local: Path):
        git = (
            SimpleGitCommand(repo_local)
            .git_opts_override(c={"core.pager": "my-config-pager"})
            .git_envs_override(GIT_PAGER="my-pager")
        )
        assert git.props.pager == "my-pager"
        assert self._git_var_pager(git) == git.props.pager


class TestLiteralPathspecsAreWhatGitUses:
    """
    ``literal_pathspecs`` agrees with how git matches ``*.txt``: literally, it matches no file.
    """

    @pytest.mark.parametrize(
        "make_git, literal",
        [
            (lambda git: git, None),
            (lambda git: git.git_envs_override(GIT_LITERAL_PATHSPECS=True), True),
            (lambda git: git.git_opts_override(literal_pathspecs=True), True),
            (
                lambda git: git.git_envs_override(GIT_LITERAL_PATHSPECS=False),
                False,
            ),
        ],
    )
    def test_a_glob_matches_only_when_not_literal(
        self, repo_local: Path, make_git: Any, literal: bool | None
    ):
        (repo_local / "a.txt").write_text("a")
        SimpleGitCommand(repo_local).add_subcmd().add("a.txt")
        git = make_git(SimpleGitCommand(repo_local))
        listed = (
            git.subcmd_unchecked().run(["ls-files", "--", "*.txt"], text=True).stdout
        )
        assert git.props.literal_pathspecs is literal
        assert (listed.strip() == "") is bool(literal)


class TestDerivedBehaviourSettingsAreWhatGitUses:
    """
    The derived behaviour settings agree with what git itself does.
    """

    @pytest.mark.parametrize(
        "make_git",
        [
            lambda git, path: git.git_opts_override(exec_path=path),
            lambda git, path: git.git_envs_override(GIT_EXEC_PATH=path),
        ],
    )
    def test_the_exec_path_is_what_git_reports(self, tmp_path: Path, make_git: Any):
        git = make_git(SimpleGitCommand(tmp_path), tmp_path / "core")
        assert git.props.exec_path == tmp_path / "core"
        assert git.exec_path() == git.props.exec_path

    @pytest.mark.parametrize(
        "make_git",
        [
            lambda git: git.git_opts_override(no_replace_objects=True),
            lambda git: git.git_envs_override(GIT_NO_REPLACE_OBJECTS=False),
        ],
    )
    def test_without_replace_objects_git_ignores_replacements(
        self, repo_local: Path, make_git: Any
    ):
        git = SimpleGitCommand(repo_local)
        hash_object = git.writing_hash_object_subcmd()
        original = hash_object.hash_object(stdin=b"original", w=True)
        replacement = hash_object.hash_object(stdin=b"replacement", w=True)
        git.subcmd_unchecked().run(["replace", original, replacement])
        assert git.props.replace_objects is None
        overridden = make_git(git)
        assert overridden.props.replace_objects is False
        shown = overridden.subcmd_unchecked().run(
            ["cat-file", "-p", original], text=True
        )
        assert shown.stdout == "original"


class TestPropsAreCached:
    def test_each_read_gives_the_same_props(self):
        git = SimpleGitCommand().git_opts_override(no_pager=True)
        assert git.props is git.props

    @pytest.mark.parametrize(
        "make_override",
        [
            lambda git: git.git_opts_override(bare=True),
            lambda git: git.git_envs_override(GIT_TRACE=True),
        ],
    )
    def test_an_override_has_new_props_and_leaves_the_earlier_ones(self, make_override):
        git = SimpleGitCommand().git_opts_override(no_pager=True)
        before = git.props
        overridden = make_override(git)
        assert overridden.props is not before
        assert overridden.props != before
        assert git.props is before
        assert (before.opts, before.envs) == ({"no_pager": True}, {})

    def test_a_clone_has_equal_props(self):
        git = CLISimpleGitCommand(
            opts=["--bare"], envs={"GIT_TRACE": "1"}
        ).git_opts_override(no_pager=True)
        clone = git.clone()
        assert (clone.props.opts, clone.props.envs) == (git.props.opts, git.props.envs)


class TestUnreadableSettings:
    def test_an_option_git_doesnt_know_raises(self):
        git = CLISimpleGitCommand(opts=["--frobnicate"])
        with pytest.raises(GitUnreadablePropsException) as raised:
            _ = git.props
        assert (
            str(raised.value)
            == "Can't read '--frobnicate' back into props: git has no such main option."
        )
        assert raised.value.exit_code == ERR_INVALID_USAGE

    def test_commands_still_run(self):
        git = CLISimpleGitCommand(envs={"GIT_TERMINAL_PROMPT": "maybe"})
        with pytest.raises(GitUnreadablePropsException):
            _ = git.props
        assert git.version().version() == SimpleGitCommand().version().version()

    def test_an_env_var_of_the_wrong_type_raises(self):
        git = CLISimpleGitCommand(envs={"GIT_TERMINAL_PROMPT": "maybe"})
        with pytest.raises(GitUnreadablePropsException) as raised:
            _ = git.props
        assert str(raised.value) == (
            "Can't read 'GIT_TERMINAL_PROMPT=maybe' back into props: "
            "the value doesn't fit the type that GitEnvVars declares for it."
        )


@pytest.mark.parametrize(
    "git",
    [
        SimpleGitCommand(),
        SimpleGitCommand().git_opts_override(
            C=[Path("a"), Path("b")], c={"a.b": "1", "c.d": True}, no_pager=True
        ),
        SimpleGitCommand().git_opts_override(
            config_env={"a.b": "ENV"}, exec_path=Path("core"), list_cmds=["main"]
        ),
        SimpleGitCommand().git_opts_override(
            git_dir=Path("x.git"),
            work_tree=Path("x"),
            namespace="n",
            attr_source="HEAD",
        ),
        SimpleGitCommand().git_opts_override(
            bare=False, literal_pathspecs=True, icase_pathspecs=True
        ),
        CLISimpleGitCommand(opts=["--namespace", "-C", "-C", "x", "--no-pager"]),
        CLISimpleGitCommand(
            opts=["-c", "a.b=1", "-P"], prefer_cli=True
        ).git_opts_override(c={"a.b": "2"}, paginate=True),
        CLISimpleGitCommand(
            opts=["-c", "a.b=1", "-P"], prefer_cli=False
        ).git_opts_override(c={"a.b": "2"}, paginate=True),
        CLISimpleGitCommand(opts=["-C", "raw"], prefer_cli=True).git_opts_override(
            C=[Path("structured")]
        ),
        CLISimpleGitCommand(opts=["-C", "raw"], prefer_cli=False).git_opts_override(
            C=[Path("structured")]
        ),
        CLISimpleGitCommand(
            opts=["--literal-pathspecs", "--no-literal-pathspecs", "--git-dir=y.git"]
        ),
    ],
)
def test_props_opts_are_what_unchecked_subcommands_give_git(git: SimpleGitCommand):
    """
    ``props.opts`` is read from the same main options that an unchecked subcommand gives git.
    """
    assert (
        parse_git_main_read_opts(git.subcmd_unchecked().git_main_cmd_args())
        == git.props.opts
    )

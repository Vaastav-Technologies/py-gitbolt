#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the one source of git's main option names: ``GIT_MAIN_OPT_CLI_NAMES`` and the constants beside it.
"""

from pathlib import Path

import pytest

from gitbolt.models import GitOpts, GitReadOpts
from gitbolt.subprocess.constants import (
    GIT_MAIN_OPT_BARE_FORM_FIELDS,
    GIT_MAIN_OPT_CLI_ALIASES,
    GIT_MAIN_OPT_CLI_NAMES,
    GIT_MAIN_OPT_EQUALS_VALUE_FIELDS,
    GIT_MAIN_OPT_FLAG_FIELDS,
    GIT_MAIN_OPT_SEPARATE_VALUE_FIELDS,
)
from gitbolt.subprocess.impl.simple import SimpleGitCommand


class TestTheNamesCoverGitReadOpts:
    def test_every_field_has_a_name_and_nothing_else_does(self):
        assert set(GIT_MAIN_OPT_CLI_NAMES) == set(GitReadOpts.__optional_keys__)

    def test_gitreadopts_has_every_field_of_gitopts(self):
        assert set(GitOpts.__optional_keys__) <= set(GitReadOpts.__optional_keys__)

    def test_names_are_distinct_but_for_the_bare_forms(self):
        bare_forms = set(GIT_MAIN_OPT_BARE_FORM_FIELDS.values())
        names = [
            name
            for field, name in GIT_MAIN_OPT_CLI_NAMES.items()
            if field not in bare_forms
        ] + list(GIT_MAIN_OPT_CLI_ALIASES.values())
        assert len(names) == len(set(names))

    @pytest.mark.parametrize(
        "field, bare", sorted(GIT_MAIN_OPT_BARE_FORM_FIELDS.items())
    )
    def test_a_bare_form_is_a_flag_with_the_name_of_its_option(
        self, field: str, bare: str
    ):
        assert GIT_MAIN_OPT_CLI_NAMES[bare] == GIT_MAIN_OPT_CLI_NAMES[field]
        assert field in GIT_MAIN_OPT_EQUALS_VALUE_FIELDS
        assert bare in GIT_MAIN_OPT_FLAG_FIELDS

    def test_an_override_cant_give_a_bare_form(self):
        assert (
            set(GIT_MAIN_OPT_BARE_FORM_FIELDS.values()) <= GitReadOpts.__optional_keys__
        )
        assert GitOpts.__optional_keys__.isdisjoint(
            GIT_MAIN_OPT_BARE_FORM_FIELDS.values()
        )

    def test_aliases_are_of_fields(self):
        assert set(GIT_MAIN_OPT_CLI_ALIASES) <= set(GIT_MAIN_OPT_CLI_NAMES)

    @pytest.mark.parametrize(
        "fields",
        [
            GIT_MAIN_OPT_FLAG_FIELDS,
            GIT_MAIN_OPT_SEPARATE_VALUE_FIELDS,
            GIT_MAIN_OPT_EQUALS_VALUE_FIELDS,
        ],
    )
    def test_value_forms_are_of_fields(self, fields: frozenset[str]):
        assert fields <= set(GIT_MAIN_OPT_CLI_NAMES)

    def test_each_field_is_a_flag_or_takes_a_value(self):
        valued = GIT_MAIN_OPT_SEPARATE_VALUE_FIELDS | GIT_MAIN_OPT_EQUALS_VALUE_FIELDS
        assert GIT_MAIN_OPT_FLAG_FIELDS.isdisjoint(valued)
        assert GIT_MAIN_OPT_FLAG_FIELDS | valued == set(GIT_MAIN_OPT_CLI_NAMES)


class TestTheNamesAreAMappingOfTheFields:
    def test_a_name_is_the_same_as_an_attribute_or_by_its_field(self):
        for field in GIT_MAIN_OPT_CLI_NAMES:
            assert GIT_MAIN_OPT_CLI_NAMES[field] == getattr(
                GIT_MAIN_OPT_CLI_NAMES, field
            )

    def test_the_fields_go_in_their_declared_order(self):
        assert list(GIT_MAIN_OPT_CLI_NAMES)[:3] == ["C", "c", "config_env"]
        assert list(GIT_MAIN_OPT_CLI_NAMES)[-1] == "version"

    def test_the_length_is_the_number_of_fields(self):
        assert len(GIT_MAIN_OPT_CLI_NAMES) == len(GitReadOpts.__optional_keys__)

    @pytest.mark.parametrize("name", ["frobnicate", "keys", "__len__", ""])
    def test_a_name_that_isnt_a_field_is_no_key(self, name: str):
        with pytest.raises(KeyError) as error:
            GIT_MAIN_OPT_CLI_NAMES[name]
        assert error.value.args == (name,)
        assert name not in GIT_MAIN_OPT_CLI_NAMES


class TestTheBuildersUseTheNames:
    @pytest.mark.parametrize(
        "field", sorted(GIT_MAIN_OPT_FLAG_FIELDS & GitOpts.__optional_keys__)
    )
    def test_a_flag(self, field: str):
        git = SimpleGitCommand().git_opts_override(**{field: True})  # type: ignore[misc] - each flag field in turn
        assert git.build_main_cmd_args() == [GIT_MAIN_OPT_CLI_NAMES[field]]

    @pytest.mark.parametrize(
        "field, value, text",
        [
            ("git_dir", Path("x.git"), str(Path("x.git"))),
            ("work_tree", Path("x"), "x"),
            ("namespace", "n", "n"),
            ("attr_source", "HEAD", "HEAD"),
        ],
    )
    def test_a_separate_value(self, field: str, value: object, text: str):
        git = SimpleGitCommand().git_opts_override(**{field: value})  # type: ignore[misc] - each field in turn
        assert git.build_main_cmd_args() == [GIT_MAIN_OPT_CLI_NAMES[field], text]

    def test_the_repeated_options(self):
        git = SimpleGitCommand().git_opts_override(
            C=[Path("a")], c={"a.b": "1"}, config_env={"c.d": "ENV"}
        )
        assert git.build_main_cmd_args() == [
            "-C",
            "a",
            "-c",
            "a.b=1",
            "--config-env",
            "c.d=ENV",
        ]

    @pytest.mark.parametrize(
        "field, value, text",
        [
            ("exec_path", Path("core"), "--exec-path=core"),
            ("list_cmds", ["main", "others"], "--list-cmds=main,others"),
        ],
    )
    def test_an_equals_only_value(self, field: str, value: object, text: str):
        git = SimpleGitCommand().git_opts_override(**{field: value})  # type: ignore[misc] - each field in turn
        assert git.build_main_cmd_args() == [text]

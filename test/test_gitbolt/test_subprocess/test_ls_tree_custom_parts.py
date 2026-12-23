#!/usr/bin/env python3
# coding=utf-8

"""
Tests for a custom args validator and CLI args builder given to ``LsTreeCommandImpl``.
"""

from pathlib import Path
from typing import Unpack, override

import pytest

from gitbolt.ls_tree import UtilLsTreeArgsValidator
from gitbolt.models import GitLsTreeOpts
from gitbolt.subprocess.impl.simple import LsTreeCommandImpl, SimpleGitCommand
from gitbolt.subprocess.ls_tree import IndividuallyOverridableLTCAB


class RefusingValidator(UtilLsTreeArgsValidator):
    """
    Refuses every call, so a test can tell that it was used.
    """

    @override
    def validate(self, tree_ish: str, **ls_tree_opts: Unpack[GitLsTreeOpts]) -> None:
        raise ValueError(f"refused {tree_ish}")


class NamesOnlyBuilder(IndividuallyOverridableLTCAB):
    """
    Always asks for names only.
    """

    @override
    def name_only_arg(self, name_only: bool | None) -> list[str]:
        return ["--name-only"]


@pytest.fixture
def git(repo_local) -> SimpleGitCommand:
    """
    Get a ``Git`` with the custom parts, in a repository whose index has the file ``a-file``.
    """
    root = Path(repo_local)
    (root / "a-file").write_text("a-file")
    plain = SimpleGitCommand(root)
    plain.add_subcmd().add("a-file")
    return plain


def _with_ls_tree(git: SimpleGitCommand, ls_tree: LsTreeCommandImpl) -> SimpleGitCommand:
    return SimpleGitCommand(git.root_dir, ls_tree_subcmd=ls_tree)


def _tree(git: SimpleGitCommand) -> str:
    """
    Write the index as a tree and get its hash.
    """
    return git.subcmd_unchecked().run(["write-tree"], text=True).stdout.strip()


def test_clone_keeps_both_parts():
    validator, builder = RefusingValidator(), NamesOnlyBuilder()
    ls_tree = LsTreeCommandImpl(
        Path("."), SimpleGitCommand(), args_validator=validator, cli_args_builder=builder
    )
    clone = ls_tree.clone()
    assert clone.args_validator is validator
    assert clone.cli_args_builder is builder


def test_custom_builder_is_used(git: SimpleGitCommand):
    custom = _with_ls_tree(
        git, LsTreeCommandImpl(git.root_dir, git, cli_args_builder=NamesOnlyBuilder())
    )
    assert custom.ls_tree_subcmd().ls_tree(_tree(git)) == "a-file"


def test_custom_builder_is_used_after_overrides(git: SimpleGitCommand):
    custom = _with_ls_tree(
        git, LsTreeCommandImpl(git.root_dir, git, cli_args_builder=NamesOnlyBuilder())
    )
    overridden = custom.git_opts_override(no_advice=True).git_envs_override(GIT_TRACE=False)
    assert overridden.ls_tree_subcmd().ls_tree(_tree(git)) == "a-file"


def test_custom_validator_is_used(git: SimpleGitCommand):
    custom = _with_ls_tree(
        git, LsTreeCommandImpl(git.root_dir, git, args_validator=RefusingValidator())
    )
    with pytest.raises(ValueError, match="^refused HEAD$"):
        custom.ls_tree_subcmd().ls_tree("HEAD")

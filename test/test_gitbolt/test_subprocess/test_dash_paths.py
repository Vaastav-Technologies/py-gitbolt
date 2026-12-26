#!/usr/bin/env python3
# coding=utf-8

"""
Tests for paths and tree-ishes that start with ``-``: git must not read them as options.
"""

from pathlib import Path

import pytest
from vt.utils.errors.error_specs import ERR_INVALID_USAGE

from gitbolt.exceptions import GitExitingException
from gitbolt.subprocess.impl.simple import SimpleGitCommand


@pytest.fixture
def git(repo_local) -> SimpleGitCommand:
    """
    Get a ``Git`` in a repository with the untracked files ``-A``, ``--stdin`` and ``other``.
    """
    root = Path(repo_local)
    for name in ("-A", "--stdin", "other"):
        (root / name).write_bytes(name.encode())
    return SimpleGitCommand(root)


def _staged(git: SimpleGitCommand) -> list[str]:
    return git.subcmd_unchecked().run(["ls-files", "--cached"], text=True).stdout.splitlines()


class TestAdd:
    def test_stages_only_the_file(self, git: SimpleGitCommand):
        git.add_subcmd().add("-A")
        assert _staged(git) == ["-A"]

    def test_stages_several_files(self, git: SimpleGitCommand):
        git.add_subcmd().add("other", "-A", verbose=True)
        assert _staged(git) == ["-A", "other"]


class TestLsTree:
    def test_lists_only_the_file(self, git: SimpleGitCommand):
        git.add_subcmd().add(".")
        tree = git.subcmd_unchecked().run(["write-tree"], text=True).stdout.strip()
        assert git.ls_tree_subcmd().ls_tree(tree, path=["-A"], name_only=True) == "-A"

    @pytest.mark.parametrize("tree_ish", ["-r", "--help", "-", "--"])
    def test_refuses_a_tree_ish_that_starts_with_a_dash(self, git: SimpleGitCommand, tree_ish: str):
        with pytest.raises(GitExitingException) as e:
            git.ls_tree_subcmd().ls_tree(tree_ish)
        assert str(e.value) == "ValueError: 'tree_ish' must not start with '-'"
        assert e.value.exit_code == ERR_INVALID_USAGE

    @pytest.mark.parametrize("path", ["-A", "--stdin", "other"])
    def test_takes_the_full_name_of_a_ref_that_starts_with_a_dash(self, git: SimpleGitCommand, path: str):
        git.add_subcmd().add(".")
        tree = git.subcmd_unchecked().run(["write-tree"], text=True).stdout.strip()
        git.subcmd_unchecked().run(["update-ref", "refs/tags/-x", tree])
        assert git.ls_tree_subcmd().ls_tree("refs/tags/-x", path=[path], name_only=True) == path


class TestHashObject:
    def test_hashes_the_file(self, git: SimpleGitCommand):
        hashing = git.writing_hash_object_subcmd()
        assert hashing.hash_object(Path("--stdin")) == hashing.hash_object(stdin=b"--stdin")

    def test_hashes_several_files(self, git: SimpleGitCommand):
        hashing = git.writing_hash_object_subcmd()
        assert hashing.hash_object(Path("other"), Path("-A")) == [
            hashing.hash_object(stdin=b"other"),
            hashing.hash_object(stdin=b"-A"),
        ]

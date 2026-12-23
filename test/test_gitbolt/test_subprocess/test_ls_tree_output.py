#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the whitespace in the output of ``ls_tree()``.
"""

from pathlib import Path

import pytest

from gitbolt.subprocess.impl.simple import SimpleGitCommand


@pytest.fixture
def git(repo_local) -> SimpleGitCommand:
    return SimpleGitCommand(Path(repo_local))


def _tree(git: SimpleGitCommand, *names: bytes) -> str:
    """
    Make a tree with an empty blob under each name and get its hash.

    ``mktree`` takes any name, also those that the file system of the computer doesn't allow.
    """
    blob = git.writing_hash_object_subcmd().hash_object(stdin=b"", w=True).encode()
    entries = b"".join(b"100644 blob " + blob + b"\t" + name + b"\0" for name in names)
    return git.subcmd_unchecked().run(["mktree", "-z"], _input=entries, text=False).stdout.decode().strip()


NAMES: tuple[bytes, ...] = (b" lead", b"mid dle", b"trail ")


class TestSpacesAreKept:
    def test_at_the_ends_of_names(self, git: SimpleGitCommand):
        tree = _tree(git, *NAMES)
        assert git.ls_tree_subcmd().ls_tree(tree, name_only=True) == " lead\nmid dle\ntrail "

    def test_at_the_ends_of_names_with_z(self, git: SimpleGitCommand):
        tree = _tree(git, *NAMES)
        assert git.ls_tree_subcmd().ls_tree(tree, name_only=True, z=True) == " lead\0mid dle\0trail \0"

    @pytest.mark.parametrize("z, end", [(False, ""), (True, "\0")])
    def test_at_the_ends_of_a_custom_format(self, git: SimpleGitCommand, z: bool, end: str):
        tree = _tree(git, b"a")
        assert git.ls_tree_subcmd().ls_tree(tree, format_="  %(path)\t ", z=z) == f"  a\t {end}"


class TestFinalLineEnding:
    def test_is_removed_once(self, git: SimpleGitCommand):
        """
        The format ends with a line ending of its own, which stays.
        """
        tree = _tree(git, b"a")
        assert git.ls_tree_subcmd().ls_tree(tree, format_="%(path)%x0a") == "a\n"

    @pytest.mark.parametrize("z", [True, False])
    def test_is_not_needed_for_an_empty_tree(self, git: SimpleGitCommand, z: bool):
        assert git.ls_tree_subcmd().ls_tree(_tree(git), z=z) == ""

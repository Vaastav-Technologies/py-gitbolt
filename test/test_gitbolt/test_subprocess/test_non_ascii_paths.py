#!/usr/bin/env python3
# coding=utf-8

"""
Tests for paths with characters outside ASCII. Git for Windows reads and writes them as UTF-8, also where the system's
code page is another one.
"""

import os
from pathlib import Path

import pytest

from gitbolt.subprocess.constants import GIT_ENCODING, GIT_ENCODING_ERRORS
from gitbolt.subprocess.exceptions import GitCmdException
from gitbolt.subprocess.hash_object_util import hash_object_stdin_input
from gitbolt.subprocess.impl.simple import SimpleGitCommand

NAME: str = "h\u00e9llo-\u65e5\u672c.txt"
NOT_UTF8: bytes = b"caf\xe9.txt"
"""
A Latin-1 name, which isn't valid UTF-8.
"""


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


def _staged(git: SimpleGitCommand) -> bytes:
    return git.subcmd_unchecked().run(["ls-files", "-z"], text=False).stdout


class TestLsTree:
    def test_gives_the_name(self, git: SimpleGitCommand):
        tree = _tree(git, NAME.encode())
        assert git.ls_tree_subcmd().ls_tree(tree, name_only=True, z=True) == f"{NAME}\0"

    def test_takes_the_name(self, git: SimpleGitCommand):
        tree = _tree(git, NAME.encode(), b"other")
        assert git.ls_tree_subcmd().ls_tree(tree, name_only=True, z=True, path=[NAME]) == f"{NAME}\0"

    def test_keeps_the_bytes_that_are_not_utf8(self, git: SimpleGitCommand):
        tree = _tree(git, NOT_UTF8)
        name = git.ls_tree_subcmd().ls_tree(tree, name_only=True, z=True)
        assert name == "caf\udce9.txt\0"
        assert name.encode("utf-8", "surrogateescape") == NOT_UTF8 + b"\0"


class TestAdd:
    @pytest.fixture(autouse=True)
    def _file(self, git: SimpleGitCommand):
        (git.root_dir / NAME).write_text("content")

    def test_takes_the_name_as_an_argument(self, git: SimpleGitCommand):
        git.add_subcmd().add(NAME)
        assert _staged(git) == NAME.encode() + b"\0"

    def test_takes_the_name_on_stdin(self, git: SimpleGitCommand):
        git.add_subcmd().add(pathspec_from_file="-", pathspec_stdin=NAME)
        assert _staged(git) == NAME.encode() + b"\0"

    def test_keeps_the_bytes_that_are_not_utf8_on_stdin(self, git: SimpleGitCommand):
        """
        Checked on git's error, which repeats the name, as not every file system can hold such a file.
        """
        with pytest.raises(GitCmdException, match="caf\udce9.txt"):
            git.add_subcmd().add(pathspec_from_file="-", pathspec_stdin="caf\udce9.txt")

    def test_gives_the_name_in_its_output(self, git: SimpleGitCommand):
        assert git.add_subcmd().add(NAME, verbose=True) == f"add '{NAME}'"


def test_output_is_read_in_the_encoding_of_the_arguments():
    """
    Otherwise a path from git's output would be another path when given back as an argument.
    """
    assert os.fsencode(NAME).decode(GIT_ENCODING, GIT_ENCODING_ERRORS) == NAME


def test_hash_object_writes_the_bytes_that_are_not_utf8():
    """
    Checked on the input itself, as not every file system can hold such a file.
    """
    assert hash_object_stdin_input(stdin=None, stdin_paths=[Path("caf\udce9.txt")]) == NOT_UTF8 + b"\n"


@pytest.mark.filterwarnings("ignore:Worktree implementations are not stable")
def test_worktree_list_gives_the_name(git: SimpleGitCommand):
    git.git_opts_override(c={"user.name": "ss", "user.email": "ss@ss.ss"}).subcmd_unchecked().run(
        ["commit", "--allow-empty", "-m", "initial commit"]
    )
    git.subcmd_unchecked().run(["worktree", "add", "--detach", f"../{NAME}"])
    assert NAME in git.worktree_subcmd().list_subcmd().list(porcelain=True, z=True)


def test_exec_path_gives_the_name():
    path = Path("h\u00e9llo-\u65e5\u672c")
    assert SimpleGitCommand().git_opts_override(exec_path=path).exec_path() == path


def test_hash_object_takes_the_name_on_stdin(git: SimpleGitCommand):
    (git.root_dir / NAME).write_bytes(b"content")
    hashing = git.writing_hash_object_subcmd()
    assert hashing.hash_object(stdin_paths=[Path(NAME)]) == [hashing.hash_object(stdin=b"content")]

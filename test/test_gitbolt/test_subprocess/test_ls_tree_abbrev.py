#!/usr/bin/env python3
# coding=utf-8

"""
Tests for the ``abbrev`` of ``ls_tree()`` in repositories of both hash algorithms.
"""

from pathlib import Path

import pytest
from vt.utils.errors.error_specs import ERR_INVALID_USAGE

from gitbolt.exceptions import GitExitingException
from gitbolt.subprocess.impl.simple import SimpleGitCommand


def _git_and_blob(root: Path, object_format: str) -> tuple[SimpleGitCommand, str]:
    """
    Make a repository with one staged file, and get its ``Git`` and the full hash of the file.
    """
    git = SimpleGitCommand(root)
    git.subcmd_unchecked().run(["init", f"--object-format={object_format}"])
    (root / "a-file").write_bytes(b"content")
    git.add_subcmd().add("a-file")
    return git, git.writing_hash_object_subcmd().hash_object(stdin=b"content")


@pytest.mark.parametrize("object_format, abbrev, length", [
    ("sha1", 0, 40),
    ("sha1", 1, 4),
    ("sha1", 7, 7),
    ("sha1", 40, 40),
    ("sha1", 41, 40),
    ("sha1", 64, 40),
    ("sha256", 0, 64),
    ("sha256", 7, 7),
    ("sha256", 41, 41),
    ("sha256", 50, 50),
    ("sha256", 64, 64),
])
def test_gives_that_many_characters_up_to_the_whole_hash(
    repo_root, object_format: str, abbrev: int, length: int
):
    git, blob = _git_and_blob(Path(repo_root), object_format)
    tree = git.subcmd_unchecked().run(["write-tree"], text=True).stdout.strip()
    assert git.ls_tree_subcmd().ls_tree(tree, object_only=True, abbrev=abbrev) == blob[:length]


@pytest.mark.parametrize("abbrev", [-1, 65])
def test_out_of_range_is_refused(abbrev: int):
    with pytest.raises(GitExitingException) as e:
        SimpleGitCommand().ls_tree_subcmd().ls_tree("HEAD", abbrev=abbrev)
    assert str(e.value) == "ValueError: abbrev must be between 0 and 64."
    assert e.value.exit_code == ERR_INVALID_USAGE

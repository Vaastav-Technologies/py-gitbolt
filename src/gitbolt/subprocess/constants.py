#!/usr/bin/env python3
# coding=utf-8

"""
constants wrt of git commands using subprocess.
"""

from collections.abc import Mapping
from typing import Final
import sys

GIT_CMD: Final[str] = "git"
GIT_ENCODING: Final[str] = "utf-8" if sys.platform == "win32" else sys.getfilesystemencoding()
"""
Encoding of the paths in git's output and stdin.

Git for Windows always uses UTF-8, whatever the system's code page is. On POSIX git passes on the bytes of a name, so
it is the encoding that Python uses for file names and arguments. A path that git gives can then be given back to it.
"""
GIT_ENCODING_ERRORS: Final[str] = "surrogateescape"
"""
How bytes that aren't valid in ``GIT_ENCODING`` are handled: they become lone surrogates, as in ``os.fsdecode()`` on
POSIX, and turn back into the same bytes when written to git's stdin. As arguments they do so only on POSIX: git for
Windows replaces them.
"""
VERSION_CMD: Final[str] = "version"
LS_TREE_CMD: Final[str] = "ls-tree"
ADD_CMD: Final[str] = "add"
HASH_OBJECT_CMD: Final[str] = "hash-object"
WORKTREE_CMD: Final[str] = "worktree"
WORKTREE_LIST_CMD: Final[str] = "list"
WORKTREE_ADD_CMD: Final[str] = "add"
WORKTREE_MOVE_CMD: Final[str] = "move"
WORKTREE_REMOVE_CMD: Final[str] = "remove"
WORKTREE_REPAIR_CMD: Final[str] = "repair"
WORKTREE_PRUNE_CMD: Final[str] = "prune"
WORKTREE_LOCK_CMD: Final[str] = "lock"
WORKTREE_UNLOCK_CMD: Final[str] = "unlock"
PROXY_ENV_VARS: Final[Mapping[str, str]] = {
    "HTTP_PROXY": "http_proxy",
    "HTTPS_PROXY": "https_proxy",
    "ALL_PROXY": "all_proxy",
    "NO_PROXY": "no_proxy",
}
"""
The env var that git gets for each proxy name of ``GitEnvVars``. See ``GitNetworkEnvVars`` for the reason.
"""

#!/usr/bin/env python3
# coding=utf-8

"""
constants wrt of git commands using subprocess.
"""

from collections.abc import Mapping
from typing import Final

GIT_CMD: Final[str] = "git"
VERSION_CMD: Final[str] = "version"
LS_TREE_CMD: Final[str] = "ls-tree"
ADD_CMD: Final[str] = "add"
HASH_OBJECT_CMD: Final[str] = "hash-object"
COMMIT_TREE_CMD: Final[str] = "commit-tree"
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

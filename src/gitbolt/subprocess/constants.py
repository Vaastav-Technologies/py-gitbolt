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

GIT_MAIN_OPT_CLI_NAMES: Final[Mapping[str, str]] = {
    "C": "-C",
    "c": "-c",
    "config_env": "--config-env",
    "exec_path": "--exec-path",
    "paginate": "--paginate",
    "no_pager": "--no-pager",
    "git_dir": "--git-dir",
    "work_tree": "--work-tree",
    "namespace": "--namespace",
    "bare": "--bare",
    "no_replace_objects": "--no-replace-objects",
    "no_lazy_fetch": "--no-lazy-fetch",
    "no_optional_locks": "--no-optional-locks",
    "no_advice": "--no-advice",
    "literal_pathspecs": "--literal-pathspecs",
    "glob_pathspecs": "--glob-pathspecs",
    "noglob_pathspecs": "--noglob-pathspecs",
    "icase_pathspecs": "--icase-pathspecs",
    "list_cmds": "--list-cmds",
    "attr_source": "--attr-source",
}
"""
The CLI name of the main option that each ``GitOpts`` field stands for: the one source of these names. Its keys are
exactly the fields of ``GitOpts``.
"""
GIT_MAIN_OPT_CLI_ALIASES: Final[Mapping[str, str]] = {
    "paginate": "-p",
    "no_pager": "-P",
}
"""
The short CLI name that git also accepts for a ``GitOpts`` field, where it has one.
"""
GIT_MAIN_OPT_FLAG_FIELDS: Final[frozenset[str]] = frozenset(
    {
        "paginate",
        "no_pager",
        "bare",
        "no_replace_objects",
        "no_lazy_fetch",
        "no_optional_locks",
        "no_advice",
        "literal_pathspecs",
        "glob_pathspecs",
        "noglob_pathspecs",
        "icase_pathspecs",
    }
)
"""
The ``GitOpts`` fields whose main option is a flag, which takes no value.
"""
GIT_MAIN_OPT_SEPARATE_VALUE_FIELDS: Final[frozenset[str]] = frozenset(
    {"C", "c", "config_env", "git_dir", "work_tree", "namespace", "attr_source"}
)
"""
The ``GitOpts`` fields whose main option can take its value as the next argument (``-C <path>``), as git 2.53.0's
``handle_options()`` (``git.c``) reads them.
"""
GIT_MAIN_OPT_EQUALS_VALUE_FIELDS: Final[frozenset[str]] = frozenset(
    {"config_env", "exec_path", "git_dir", "work_tree", "namespace", "attr_source", "list_cmds"}
)
"""
The ``GitOpts`` fields whose main option can take its value after ``=`` (``--git-dir=<path>``), as git 2.53.0's
``handle_options()`` reads them. ``--exec-path`` and ``--list-cmds`` take it only so: a bare ``--exec-path`` prints the
path and exits.
"""
GIT_MAIN_OPT_SHALLOW_FILE: Final[str] = "--shallow-file"
"""
The main option that ``GitOpts`` has no field for, but git takes, with its value as the next argument.
"""

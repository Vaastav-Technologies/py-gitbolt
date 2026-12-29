#!/usr/bin/env python3
# coding=utf-8

"""
constants wrt of git commands using subprocess.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Final, cast, override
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

@dataclass(frozen=True, eq=False)
class GitMainOptCliNames(Mapping[str, str]):
    """
    The CLI name of the main option that each ``GitReadOpts`` field stands for.

    Read a name as an attribute named after its field (``GIT_MAIN_OPT_CLI_NAMES.html_path``), or by the field's name, as
    a ``Mapping`` (``GIT_MAIN_OPT_CLI_NAMES[field]``), for code that goes through the fields. Its fields are exactly
    those of ``GitReadOpts``, which has those of ``GitOpts`` and the ones an override can't set.

    Examples:

      * A name is an attribute, or the value of its field's name:

        >>> GIT_MAIN_OPT_CLI_NAMES.html_path
        '--html-path'

        >>> GIT_MAIN_OPT_CLI_NAMES["C"]
        '-C'

      * A name that isn't a field's is no key:

        >>> GIT_MAIN_OPT_CLI_NAMES["frobnicate"]
        Traceback (most recent call last):
        KeyError: 'frobnicate'
    """

    C: str = "-C"
    c: str = "-c"
    config_env: str = "--config-env"
    exec_path: str = "--exec-path"
    paginate: str = "--paginate"
    no_pager: str = "--no-pager"
    git_dir: str = "--git-dir"
    work_tree: str = "--work-tree"
    namespace: str = "--namespace"
    bare: str = "--bare"
    no_replace_objects: str = "--no-replace-objects"
    no_lazy_fetch: str = "--no-lazy-fetch"
    no_optional_locks: str = "--no-optional-locks"
    no_advice: str = "--no-advice"
    literal_pathspecs: str = "--literal-pathspecs"
    glob_pathspecs: str = "--glob-pathspecs"
    noglob_pathspecs: str = "--noglob-pathspecs"
    icase_pathspecs: str = "--icase-pathspecs"
    list_cmds: str = "--list-cmds"
    attr_source: str = "--attr-source"
    shallow_file: str = "--shallow-file"
    no_literal_pathspecs: str = "--no-literal-pathspecs"
    get_exec_path: str = "--exec-path"
    html_path: str = "--html-path"
    man_path: str = "--man-path"
    info_path: str = "--info-path"
    help: str = "--help"
    version: str = "--version"

    @override
    def __getitem__(self, field: str) -> str:
        """
        Get the CLI name of the main option that ``field`` stands for.

        It takes constant time: ``field`` is looked up in the dict of fields that ``dataclass`` builds once for the
        class, and that keeps their order for ``__iter__``.

        :raises KeyError: when ``field`` isn't a field of ``GitReadOpts``.
        """
        if field not in self.__dataclass_fields__:
            raise KeyError(field)
        return cast(str, getattr(self, field))

    @override
    def __iter__(self) -> Iterator[str]:
        """
        Go through the field names, in the order of the fields.
        """
        return iter(self.__dataclass_fields__)

    @override
    def __len__(self) -> int:
        """
        Get the number of fields.
        """
        return len(self.__dataclass_fields__)


GIT_MAIN_OPT_CLI_NAMES: Final[GitMainOptCliNames] = GitMainOptCliNames()
"""
The CLI names of git's main options: the one source of these names. See ``GitMainOptCliNames``.
"""
GIT_MAIN_OPT_CLI_ALIASES: Final[Mapping[str, str]] = {
    "paginate": "-p",
    "no_pager": "-P",
    "help": "-h",
    "version": "-v",
}
"""
The short CLI name that git also accepts for a ``GitReadOpts`` field, where it has one.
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
        "no_literal_pathspecs",
        "get_exec_path",
        "html_path",
        "man_path",
        "info_path",
        "help",
        "version",
    }
)
"""
The ``GitReadOpts`` fields whose main option is a flag, which takes no value.
"""
GIT_MAIN_OPT_SEPARATE_VALUE_FIELDS: Final[frozenset[str]] = frozenset(
    {"C", "c", "config_env", "git_dir", "work_tree", "namespace", "attr_source", "shallow_file"}
)
"""
The ``GitReadOpts`` fields whose main option can take its value as the next argument (``-C <path>``), as git 2.53.0's
``handle_options()`` (``git.c``) reads them.
"""
GIT_MAIN_OPT_EQUALS_VALUE_FIELDS: Final[frozenset[str]] = frozenset(
    {"config_env", "exec_path", "git_dir", "work_tree", "namespace", "attr_source", "list_cmds"}
)
"""
The ``GitReadOpts`` fields whose main option can take its value after ``=`` (``--git-dir=<path>``), as git 2.53.0's
``handle_options()`` reads them. ``--exec-path`` and ``--list-cmds`` take it only so: a bare ``--exec-path`` prints the
path and exits, and is ``get_exec_path`` (see ``GIT_MAIN_OPT_BARE_FORM_FIELDS``).
"""
GIT_MAIN_OPT_BARE_FORM_FIELDS: Final[Mapping[str, str]] = {"exec_path": "get_exec_path"}
"""
The ``GitReadOpts`` field that each field's main option stands for when it is given bare, without its value. A bare
``--exec-path`` prints a path and exits instead of setting one, so it is a flag of its own, ``get_exec_path``, which
has the same CLI name and isn't in ``GitOpts``.
"""
GIT_MAIN_OPT_LIST_FIELDS: Final[frozenset[str]] = frozenset({"C"})
"""
The ``GitReadOpts`` fields that each of their main options adds a value to, in order (every ``-C``).
"""
GIT_MAIN_OPT_DICT_FIELDS: Final[frozenset[str]] = frozenset({"c", "config_env"})
"""
The ``GitReadOpts`` fields that each of their main options adds a key to (``-c`` and ``--config-env``). A key given
again keeps its last value.
"""

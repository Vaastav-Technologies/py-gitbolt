#!/usr/bin/env python3
# coding=utf-8

"""
models and datatypes related to git and git subcommands.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from functools import cached_property
from pathlib import Path
from typing import Any, Final, TypedDict, Sequence, Literal, cast

from vt.utils.commons.commons.core_py import UNSET, Unset, not_none_not_unset


# git main command options
class GitOpts(TypedDict, total=False):
    """
    All the parameters are mirrors of the options of the ``git`` CLI command
    from `git documentation <https://git-scm.com/docs/git>`_.

    These options are applied before any git subcommand (like ``log``, ``commit``, etc.).

    For example, in ``git --no-pager log -1 master`` git command, ``--no-pager`` is the main command option.

    A ``bool`` option is a flag: ``True`` passes it to git and ``False`` leaves it out, also when that overrides an
    earlier ``True``. It doesn't remove a flag that was given to the ``Git`` as plain text.
    """

    C: Sequence[Path] | Unset | None
    """
    Mirror of ``-C <path>``.

    Run as if git was started in the specified path(s) instead of the current working directory.
    Can be specified multiple times.

    The paths apply one after another, starting from the directory of the ``Git``: ``C=[Path("in"), Path("inner")]`` runs
    in its ``in/inner``. As in git, each path must exist, also for a command that doesn't need a directory.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt--Cltpathgt>`_.
    """

    c: dict[str, str | bool | None | Unset] | None | Unset
    """
    Mirror of ``-c <name>=<value>``.

    Sets a configuration variable for the duration of the git command.
    Equivalent to using ``git config`` temporarily.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt--cltnamegtltvaluegt>`_.
    """

    config_env: dict[str, str] | None | Unset
    """
    Mirror of ``--config-env=<name>=<env-var>``.

    Set configuration variables from environment variables, useful in environments where configuration is set externally.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---config-envltnamegtltenvvargt>`_.
    """

    exec_path: Path | None | Unset
    """
    Mirror of ``--exec-path=<path>``.

    git runs its programs (git-core executables) from this directory instead of the one from ``GIT_EXEC_PATH`` or its
    compiled-in one. If not set, git uses those.

    A bare ``--exec-path`` makes git print that directory and exit, without running the subcommand, so an override
    can't give it. ``Git.exec_path()`` reads the directory, and ``GitReadOpts.get_exec_path`` reports a bare one that
    is read back.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---exec-pathltpathgt>`_.
    """

    paginate: bool | None | Unset
    """
    Mirror of ``--paginate``.

    Forces git to use a pager for output, even if stdout is not a terminal.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---paginate>`_.
    """

    no_pager: bool | None | Unset
    """
    Mirror of ``--no-pager``.

    Disables the use of a pager for output.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---no-pager>`_.
    """

    git_dir: Path | None | Unset
    """
    Mirror of ``--git-dir=<path>``.

    Sets the path to the git repository (i.e., the ``.git`` directory).

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---git-dirltpathgt>`_.
    """

    work_tree: Path | None | Unset
    """
    Mirror of ``--work-tree=<path>``.

    Sets the working tree root for the repository.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---work-treeltpathgt>`_.
    """

    namespace: str | None | Unset
    """
    Mirror of ``--namespace=<namespace>``.

    Sets the git namespace for refs, useful in server environments or special ref layouts.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---namespaceltpathgt>`_.
    """

    bare: bool | None | Unset
    """
    Mirror of ``--bare``.

    Treat the repository as a bare repository.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---bare>`_.
    """

    no_replace_objects: bool | None | Unset
    """
    Mirror of ``--no-replace-objects``.

    Disables use of replacement objects that might otherwise override objects in the repo.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---no-replace-objects>`_.
    """

    no_lazy_fetch: bool | None | Unset
    """
    Mirror of ``--no-lazy-fetch``.

    Prevents git from auto-fetching missing objects on demand.
    Introduced in newer git versions.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---no-lazy-fetch>`_.
    """

    no_optional_locks: bool | None | Unset
    """
    Mirror of ``--no-optional-locks``.

    Prevents git from taking optional locks (used for performance tuning).

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---no-optional-locks>`_.
    """

    no_advice: bool | None | Unset
    """
    Mirror of ``--no-advice``.

    Suppresses all advice messages that git might normally print.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---no-advice>`_.
    """

    literal_pathspecs: bool | None | Unset
    """
    Mirror of ``--literal-pathspecs``.

    Treat pathspecs literally (no wildcards, no globbing).

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---literal-pathspecs>`_.
    """

    glob_pathspecs: bool | None | Unset
    """
    Mirror of ``--glob-pathspecs``.

    Enable globbing in pathspecs.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---glob-pathspecs>`_.
    """

    noglob_pathspecs: bool | None | Unset
    """
    Mirror of ``--noglob-pathspecs``.

    Disable globbing for pathspecs.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---noglob-pathspecs>`_.
    """

    icase_pathspecs: bool | None | Unset
    """
    Mirror of ``--icase-pathspecs``.

    Makes pathspecs case-insensitive (useful on case-insensitive filesystems).

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---icase-pathspecs>`_.
    """

    list_cmds: Sequence[str] | None | Unset
    """
    Mirror of ``--list-cmds=<group>[,<group>...]``.

    Used to list available commands grouped by category. Git lists them and exits as soon as it reads this
    option, so it runs no subcommand and ignores the options after it. Options are passed in the order they were first
    set: set the ones that groups like ``alias`` and ``config`` depend on, such as ``C``, before this one.
    An empty sequence leaves the option out.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---list-cmdsltgroupgtltgroupgt82308203>`_.
    """

    attr_source: str | None | Unset
    """
    Mirror of ``--attr-source=<tree-ish>``.

    Specifies the source tree for attribute lookups.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---attr-sourcelttree-ishgt>`_.
    """


class GitReadOpts(GitOpts, total=False):
    """
    The main options of a ``Git``, as read back from what git is given: those of ``GitOpts``, plus the main options git
    takes that an override can't set.

    An override can't set these, as each one either makes git do something other than run the subcommand, or is for
    git's own use. They can still reach git as text, as from the command line, so reading back what git is given needs
    them.
    """

    shallow_file: Path
    """
    Mirror of ``--shallow-file <file>``.

    git reads the repository's shallow commits from this file instead of from its own. It is undocumented, and git
    passes it to its own programs.
    """

    no_literal_pathspecs: bool
    """
    Mirror of ``--no-literal-pathspecs``.

    git sets ``GIT_LITERAL_PATHSPECS=0``, which turns off ``--literal-pathspecs`` given before it.
    """

    get_exec_path: bool
    """
    Mirror of a bare ``--exec-path``, given without a path.

    git prints the directory of its programs (git-core executables) and exits, without running the subcommand.
    ``Git.exec_path()`` reads it. ``--exec-path=<path>``, which sets that directory, is ``exec_path``.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---exec-pathltpathgt>`_.
    """

    html_path: bool
    """
    Mirror of ``--html-path``.

    git prints the directory where its HTML documentation is installed and exits, without running the subcommand.
    ``Git.html_path()`` reads it.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---html-path>`_.
    """

    man_path: bool
    """
    Mirror of ``--man-path``.

    git prints the directory of its manpages and exits, without running the subcommand. ``Git.man_path()`` reads it.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---man-path>`_.
    """

    info_path: bool
    """
    Mirror of ``--info-path``.

    git prints the directory of its Info files and exits, without running the subcommand. ``Git.info_path()`` reads it.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---info-path>`_.
    """

    help: bool
    """
    Mirror of ``-h`` and ``--help``.

    git stops reading its main options here and runs ``git help`` with the arguments that follow, instead of the
    subcommand.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---help>`_.
    """

    version: bool
    """
    Mirror of ``-v`` and ``--version``.

    git stops reading its main options here and runs ``git version`` with the arguments that follow, instead of the
    subcommand.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt---version>`_.
    """


# region git env vars
class GitCommitEnvVars(TypedDict, total=False):
    """
    Env vars mirroring: https://git-scm.com/docs/git#_git_commits
    """

    GIT_AUTHOR_NAME: str | Unset
    GIT_AUTHOR_EMAIL: str | Unset
    GIT_AUTHOR_DATE: str | datetime | int | Unset
    GIT_COMMITTER_NAME: str | Unset
    GIT_COMMITTER_EMAIL: str | Unset
    GIT_COMMITTER_DATE: str | datetime | int | Unset


class GitSysEnvVars(TypedDict, total=False):
    """
    Env vars mirroring: https://git-scm.com/docs/git#_system
    """

    HOME: Path | Unset


class GitEditorEnvVars(TypedDict, total=False):
    """
    Env vars mirroring: https://git-scm.com/docs/git#_system
    """

    GIT_EDITOR: str | Unset
    GIT_PAGER: str | Unset


class GitSSHEnvVars(TypedDict, total=False):
    """
    Env vars mirroring: https://git-scm.com/docs/git#_system
    """

    GIT_SSH: Path | Unset
    GIT_SSH_COMMAND: str | Unset


class GitConfigEnvVars(TypedDict, total=False):
    """
    Env vars mirroring: https://git-scm.com/docs/git#_system
    """

    GIT_CONFIG_NOSYSTEM: Literal[1] | bool | Unset
    GIT_CONFIG_GLOBAL: Path | Unset
    GIT_ADVICE: Literal[0] | bool | Unset


class GitRepoEnvVars(TypedDict, total=False):
    """
    Env vars mirroring: https://git-scm.com/docs/git#_the_git_repository
    """

    GIT_DIR: Path | Unset
    GIT_WORK_TREE: Path | Unset
    GIT_INDEX_FILE: Path | Unset
    GIT_OBJECT_DIRECTORY: Path | Unset
    GIT_ALTERNATE_OBJECT_DIRECTORIES: Path | Unset


class GitMainOptEnvVars(TypedDict, total=False):
    """
    Env vars that do what a main ``git`` option does.

    Env vars mirroring: https://git-scm.com/docs/git#_other

    Each one has the effect of the main option named in its docstring, which ``GitOpts`` or ``GitReadOpts`` holds.
    The main option wins when both are given, as git sets the env var from it. ``GIT_DIR`` and
    ``GIT_WORK_TREE`` mirror main options too, but stay in ``GitRepoEnvVars``, as git documents them with the
    repository.
    """

    GIT_NO_REPLACE_OBJECTS: Literal[1] | bool | Unset
    """
    Ignore replacement refs when looking up objects, as ``--no-replace-objects`` (``GitOpts.no_replace_objects``) does.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt-codeGITNOREPLACEOBJECTScode>`_.
    """

    GIT_NAMESPACE: str | Unset
    """
    Work in the namespace ``refs/namespaces/<value>/``, as ``--namespace`` (``GitOpts.namespace``) does.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt-codeGITNAMESPACEcode>`_.
    """

    GIT_SHALLOW_FILE: Path | Unset
    """
    Read the repository's shallow commits from this file, as ``--shallow-file`` (``GitReadOpts.shallow_file``) does.

    It is undocumented, and git passes it to its own programs (``setup.c`` in git 2.53.0).
    """

    GIT_LITERAL_PATHSPECS: Literal[0, 1] | bool | Unset
    """
    Take every pathspec literally, as ``--literal-pathspecs`` (``GitOpts.literal_pathspecs``) does. A false value
    turns it off, as ``--no-literal-pathspecs`` (``GitReadOpts.no_literal_pathspecs``) does.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt-codeGITLITERALPATHSPECScode>`_.
    """

    GIT_GLOB_PATHSPECS: Literal[0, 1] | bool | Unset
    """
    Take every pathspec as a glob, as ``--glob-pathspecs`` (``GitOpts.glob_pathspecs``) does.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt-codeGITGLOBPATHSPECScode>`_.
    """

    GIT_NOGLOB_PATHSPECS: Literal[0, 1] | bool | Unset
    """
    Take every pathspec literally but for its magic, as ``--noglob-pathspecs`` (``GitOpts.noglob_pathspecs``)
    does.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt-codeGITNOGLOBPATHSPECScode>`_.
    """

    GIT_ICASE_PATHSPECS: Literal[0, 1] | bool | Unset
    """
    Match every pathspec in any case, as ``--icase-pathspecs`` (``GitOpts.icase_pathspecs``) does.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt-codeGITICASEPATHSPECScode>`_.
    """

    GIT_NO_LAZY_FETCH: Literal[0, 1] | bool | Unset
    """
    Don't fetch missing objects from a promisor remote on demand, as ``--no-lazy-fetch`` (``GitOpts.no_lazy_fetch``)
    does.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt-codeGITNOLAZYFETCHcode>`_.
    """

    GIT_OPTIONAL_LOCKS: Literal[0, 1] | bool | Unset
    """
    A false value skips the locks that are optional, as ``--no-optional-locks`` (``GitOpts.no_optional_locks``) does.
    git takes them when it is unset.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt-codeGITOPTIONALLOCKScode>`_.
    """

    GIT_EXEC_PATH: Path | Unset
    """
    Run git's programs (git-core executables) from this directory, as ``--exec-path=<path>`` (``GitOpts.exec_path``)
    does. git ignores an empty one.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt-codeGITEXECPATHcode>`_.
    """

    GIT_ATTR_SOURCE: str | Unset
    """
    Read gitattributes from this tree-ish instead of the working tree, as ``--attr-source`` (``GitOpts.attr_source``)
    does.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt-codeGITATTRSOURCEcode>`_.
    """


class GitNetworkEnvVars(TypedDict, total=False):
    """
    Git network related env vars.

    The proxy env vars are named in upper case here, like the others, but git gets them in lower case: that works on every
    system, while git ignores ``HTTP_PROXY`` on systems other than Windows. Only the names set by ``git_envs_override()``
    are changed so. A plain environment, given to a ``Git`` or to a single run, goes to git as it is. If it sets one of
    them in upper case too, git uses the lower-case one, which is the override. On Windows, where env var names ignore
    case, git uses the plain one instead if it is given to a single run or is set to take priority over the overrides.

    The ``http.proxy`` config wins over the first three, and ``NO_PROXY`` applies to it too.
    """

    GIT_TERMINAL_PROMPT: Literal[0, 1] | bool | Unset
    GIT_HTTP_USER_AGENT: str | Unset
    HTTP_PROXY: str | Unset
    """
    Proxy for ``http://`` remotes. Git gets it as ``http_proxy``.
    """
    HTTPS_PROXY: str | Unset
    """
    Proxy for ``https://`` remotes. Git gets it as ``https_proxy``.
    """
    ALL_PROXY: str | Unset
    """
    Proxy for HTTP(S) remotes that the other two don't cover. It doesn't apply to ``ssh://`` and ``git://`` remotes. Git
    gets it as ``all_proxy``.
    """
    NO_PROXY: str | Unset
    """
    Comma-separated hosts to reach without a proxy. Git gets it as ``no_proxy``.
    """


GIT_TRACE_TYPE = Literal[0] | bool | Literal[1, 2] | Path | Literal[3, 4, 5, 6, 7, 8, 9]
"""
Takes values as declared in https://git-scm.com/docs/git#Documentation/git.txt-codeGITTRACEcode
"""


class GitTraceEnvVars(TypedDict, total=False):
    """
    Env vars mirroring: https://git-scm.com/docs/git#_other

    ``GitLogEnvVars`` adds more trace env vars to these. Neither has all that git documents (e.g. ``GIT_TRACE_REFS``).
    """

    GIT_TRACE: GIT_TRACE_TYPE | Unset
    """
    General tracing facility.

    Traces command execution, arguments, and key internal operations.
    Docs: https://git-scm.com/docs/git#Documentation/git.txt-codeGITTRACEcode
    """

    GIT_TRACE_SETUP: GIT_TRACE_TYPE | Unset
    """
    Traces repository, environment, and config discovery setup.
    Docs: https://git-scm.com/docs/git#Documentation/git.txt-codeGITTRACESETUPcode
    """

    GIT_TRACE_PACKET: GIT_TRACE_TYPE | Unset
    """
    Traces Git protocol packet communication (push, fetch, etc.).
    Docs: https://git-scm.com/docs/git#Documentation/git.txt-codeGITTRACEPACKETcode
    """

    GIT_TRACE_PERFORMANCE: GIT_TRACE_TYPE | Unset
    """
    Logs performance data including timing metrics for Git operations.
    Docs: https://git-scm.com/docs/git#Documentation/git.txt-codeGITTRACEPERFORMANCEcode
    """


class GitLogEnvVars(GitTraceEnvVars, total=False):
    """
    Git environment variables related to git's internal debugging, logging, and performance tracing.

    These allow developers and advanced users to inspect Git's internal behavior.
    For details, see: https://git-scm.com/docs/git

    All variables support:
    - `False` or `0`: disabled
    - `True`, `1` or `2`: write trace to stderr
    - 3 to 9: write trace to that file descriptor, which git must have inherited as open
    - `Path`: append trace to the file. It must be absolute, as git refuses a relative one
    """

    GIT_TRACE_PACK_ACCESS: GIT_TRACE_TYPE | Unset
    """
    Traces accesses to objects inside packfiles.
    Docs: https://git-scm.com/docs/git#Documentation/git.txt-codeGITTRACEPACKACCESScode
    """

    GIT_TRACE_SHALLOW: GIT_TRACE_TYPE | Unset
    """
    Traces shallow clone logic and interaction with shallow files.
    Docs: https://git-scm.com/docs/git#Documentation/git.txt-codeGITTRACESHALLOWcode
    """

    GIT_TRACE_CURL: GIT_TRACE_TYPE | Unset
    """
    Traces all libcurl activity used for HTTP/HTTPS communication.
    Useful for diagnosing HTTPS issues.
    Docs: https://git-scm.com/docs/git#Documentation/git.txt-codeGITTRACECURLcode
    """

    GIT_REDACT_COOKIES: str | Unset
    """
    Comma-separated list of cookie names to redact in curl trace logs.

    Prevents sensitive information from appearing in trace logs.
    Docs: https://git-scm.com/docs/git#Documentation/git.txt-codeGITREDACTCOOKIEScode
    """


class GitGPGEnvVars(TypedDict, total=False):
    """
    Environment variables related to GPG and git.
    """

    GNUPGHOME: Path
    """
    GPG will use this path for operations.
    """


class GitEnvVars(
    GitCommitEnvVars,
    GitEditorEnvVars,
    GitSSHEnvVars,
    GitLogEnvVars,
    GitConfigEnvVars,
    GitRepoEnvVars,
    GitNetworkEnvVars,
    GitMainOptEnvVars,
    GitSysEnvVars,
    GitGPGEnvVars,
):
    """
    Environment variables that control Git's runtime behavior.

    These variables correspond to official Git environment variables
    described in the Git documentation:

    - General environment variables: https://git-scm.com/docs/git#_environment_variables
    - Git Trace variables: https://git-scm.com/book/en/v2/Git-Internals-Environment-Variables
    - Git configuration environment variables: https://git-scm.com/docs/git-config#Documentation/git-config.txt

    Each field corresponds to a known environment variable that influences
    Git's operation or configuration during execution.

    All variables are optional and can be set to control specific aspects
    of Git's behavior.

    Git gets each value as given, ``False`` included, and decides what it means. It takes ``GIT_NO_REPLACE_OBJECTS`` as
    on whenever it is set, so ``False`` turns that on too. ``UNSET`` leaves a variable out, also when it overrides an
    earlier value.
    """

    pass


# endregion


# git add subcommand options
class GitAddOpts(TypedDict, total=False):
    """
    All the parameters mirror the options for the ``git add`` subcommand as described in the
    official `git add documentation <https://git-scm.com/docs/git-add>`_.

    These options allow fine-grained control over how files are staged in the Git index.

    All options except:

    * ``pathspec_from_file``: mimics ``--pathspec-from-file``.
    * ``pathspec_file_nul``: mimics ``--pathspec-file-nul``
    * ``pathspec``: mimics the [<pathspec>...] in documentation.
    * ``pathspec_stdin``: stdin emulator, required when ``--pathspec-from-file`` is ``-`` (- is stdin).
    """

    verbose: bool
    """
    Mirror of ``--verbose``.

    Show files as they are added.

    Useful for tracking which files are being staged when using wildcard patterns or when adding many files.
    """

    dry_run: bool
    """
    Mirror of ``--dry-run``.

    Show what would be done without actually performing the add.

    No actual changes are made to the index.
    """

    force: bool
    """
    Mirror of ``--force`` or ``-f``.

    Allow adding otherwise ignored files.

    This is useful when a file is matched by `.gitignore` but still needs to be explicitly added.
    """

    interactive: bool
    """
    Mirror of ``--interactive`` or ``-i``.

    Interactively choose hunks or files to stage.

    Launches an interactive UI that allows selection of changes to be added.
    """

    patch: bool
    """
    Mirror of ``--patch`` or ``-p``.

    Interactively choose hunks to stage in a patch-like UI.

    Useful when you want to commit only parts of a file.
    """

    edit: bool
    """
    Mirror of ``--edit`` or ``-e``.

    Open an editor to manually edit the diff being added.

    Not commonly used outside specialized workflows.
    """

    no_all: bool | None
    """
    Mirror of ``--no-all`` or ``--all``.

    Controls whether changes to tracked files not explicitly listed are added.

    If ``True``, equivalent to ``--no-all`` (do not stage deletions).
    If ``False``, equivalent to ``--all`` (stage deletions and modifications).
    If ``None``, neither flag is passed.
    """

    no_ignore_removal: bool | None
    """
    Mirror of ``--no-ignore-removal`` or ``--ignore-removal``.

    Controls whether ignored files that are removed should be staged as deletions.

    If ``True``, equivalent to ``--no-ignore-removal``.
    If ``False``, equivalent to ``--ignore-removal``.
    If ``None``, neither flag is passed.
    """

    sparse: bool
    """
    Mirror of ``--sparse``.

    Allow updating entries outside of the sparse-checkout cone.

    Used with sparse checkouts to update entries not in the current working cone.
    """

    intent_to_add: bool
    """
    Mirror of ``--intent-to-add``.

    Record an intent-to-add entry for a file that does not yet exist in the index.

    Useful in partial clone scenarios or when you want to mark a file for future content.
    """

    refresh: bool
    """
    Mirror of ``--refresh``.

    Refresh the index without actually adding files.

    This updates the index's stat information to match the working tree.
    """

    ignore_errors: bool
    """
    Mirror of ``--ignore-errors``.

    Continue adding files even if some files cannot be added.

    Use with caution, as it may silently skip files with problems.
    """

    ignore_missing: bool
    """
    Mirror of ``--ignore-missing``.

    Silently skip missing files instead of reporting an error.

    Useful for scripting workflows where some files may not be present.
    """

    renormalize: bool
    """
    Mirror of ``--renormalize``.

    Apply the current content filters (e.g., line endings) to staged files.

    Useful after changing `.gitattributes` to ensure files are normalized properly.
    """

    chmod: Literal["+x", "-x"]
    """
    Mirror of ``--chmod={+x,-x}``.

    Apply executable permission changes to added files.

    ``+x`` makes the file executable, ``-x`` removes the executable bit.
    """


class GitLsTreeOpts(TypedDict, total=False):
    """
    All the parameters mirror the options for the ``git ls-tree`` subcommand as described in the
    official `git ls-tree documentation <https://git-scm.com/docs/git-ls-tree>`_.

    These options allow introspection into the contents of a tree object in Git, including filtering,
    formatting, and controlling recursion.

    The required positional argument ``tree_ish`` (e.g., a commit, branch, or tree hash) is excluded from this dict.
    """

    d: bool
    """
    Mirror of ``-d``.

    Show only the named tree entries themselves, not their children.

    Useful for showing just directory entries at the current level, rather than listing all contents recursively.
    """

    r: bool
    """
    Mirror of ``-r``.

    Recurse into sub-trees.

    Allows the command to descend recursively into directories to show nested files.
    """

    t: bool
    """
    Mirror of ``-t``.

    Show tree entries even when recursing.

    Without this, only blobs (files) are shown when ``-r`` is used. With ``-t``, directory entries are shown too.
    """

    long: bool
    """
    Mirror of ``-l``.

    Show object size and mode information (long listing format).

    Includes blob size and extended information similar to ``ls -l`` in Unix.
    """

    z: bool
    """
    Mirror of ``-z``.

    Output entries terminated with NUL characters instead of newlines.

    Useful when paths may contain special characters or when scripting.
    """

    name_only: bool
    """
    Mirror of ``--name-only``.

    Show only the file names (without mode, type, object, or size).

    Useful for extracting just the file paths from the tree object.
    """

    name_status: bool
    """
    Mirror of ``--name-status``.

    Show the names and status of the objects in the tree (added, modified, deleted).

    Useful for understanding the changes represented by the tree entries.
    """

    object_only: bool
    """
    Mirror of ``--object-only``.

    Show only the object IDs (SHA1 hashes) of the tree entries.

    Excludes path names and other metadata from output.
    """

    full_name: bool
    """
    Mirror of ``--full-name``.

    Show full paths relative to the root of the tree.

    This overrides Git’s default behavior of printing paths relative to the current working directory.
    """

    full_tree: bool
    """
    Mirror of ``--full-tree``.

    Pretend as if the command is run from the root of the working tree.

    This affects path filtering and is often used in scripts for predictable output.
    """

    abbrev: int
    """
    Mirror of ``--abbrev=<n>``.

    Specify the least number of digits for abbreviated object names, from 0 to 64 (the length of a SHA-256 hash). Git
    gives more digits where that many don't identify the object uniquely. 0 gives the whole hash, and git raises 1 to 3
    to its minimum of 4.

    Git typically shortens object hashes in output; this controls the length explicitly.
    """

    format_: str
    """
    Mirror of ``--format=<format>``.

    Customize the output format.

    This is useful for scripting or processing structured output.
    """

    path: list[str]
    """
    Mimics the optional ``[--] <path>...`` component of the command.

    Restrict the tree listing to specific paths or directories.

    Works similarly to pathspec in other Git commands.
    """


# region names of the keys
@dataclass(frozen=True)
class GitReadOptNames:
    """
    The name of each ``GitReadOpts`` key, as an attribute of the same name.

    Code that looks up a key by a name it holds, rather than as a literal of a ``TypedDict``, takes the name from
    here, so that mypy catches a misspelt one. Its fields are exactly the keys of ``GitReadOpts``.

    Examples:

      * A key's name is the attribute of that name:

        >>> GIT_READ_OPT_NAMES.glob_pathspecs
        'glob_pathspecs'
    """

    C: str = "C"
    c: str = "c"
    config_env: str = "config_env"
    exec_path: str = "exec_path"
    paginate: str = "paginate"
    no_pager: str = "no_pager"
    git_dir: str = "git_dir"
    work_tree: str = "work_tree"
    namespace: str = "namespace"
    bare: str = "bare"
    no_replace_objects: str = "no_replace_objects"
    no_lazy_fetch: str = "no_lazy_fetch"
    no_optional_locks: str = "no_optional_locks"
    no_advice: str = "no_advice"
    literal_pathspecs: str = "literal_pathspecs"
    glob_pathspecs: str = "glob_pathspecs"
    noglob_pathspecs: str = "noglob_pathspecs"
    icase_pathspecs: str = "icase_pathspecs"
    list_cmds: str = "list_cmds"
    attr_source: str = "attr_source"
    shallow_file: str = "shallow_file"
    no_literal_pathspecs: str = "no_literal_pathspecs"
    get_exec_path: str = "get_exec_path"
    html_path: str = "html_path"
    man_path: str = "man_path"
    info_path: str = "info_path"
    help: str = "help"
    version: str = "version"


GIT_READ_OPT_NAMES: Final[GitReadOptNames] = GitReadOptNames()
"""
The names of the ``GitReadOpts`` keys. See ``GitReadOptNames``.
"""


@dataclass(frozen=True)
class GitEnvVarNames:
    """
    The name of each ``GitEnvVars`` key, as an attribute of the same name.

    Code that looks up an env var by a name it holds, rather than as a literal of a ``TypedDict``, takes the name from
    here, so that mypy catches a misspelt one. Its fields are exactly the keys of ``GitEnvVars``.

    Examples:

      * An env var's name is the attribute of that name:

        >>> GIT_ENV_VAR_NAMES.GIT_DIR
        'GIT_DIR'
    """

    GIT_AUTHOR_NAME: str = "GIT_AUTHOR_NAME"
    GIT_AUTHOR_EMAIL: str = "GIT_AUTHOR_EMAIL"
    GIT_AUTHOR_DATE: str = "GIT_AUTHOR_DATE"
    GIT_COMMITTER_NAME: str = "GIT_COMMITTER_NAME"
    GIT_COMMITTER_EMAIL: str = "GIT_COMMITTER_EMAIL"
    GIT_COMMITTER_DATE: str = "GIT_COMMITTER_DATE"
    GIT_EDITOR: str = "GIT_EDITOR"
    GIT_PAGER: str = "GIT_PAGER"
    GIT_SSH: str = "GIT_SSH"
    GIT_SSH_COMMAND: str = "GIT_SSH_COMMAND"
    GIT_TRACE: str = "GIT_TRACE"
    GIT_TRACE_SETUP: str = "GIT_TRACE_SETUP"
    GIT_TRACE_PACKET: str = "GIT_TRACE_PACKET"
    GIT_TRACE_PERFORMANCE: str = "GIT_TRACE_PERFORMANCE"
    GIT_TRACE_PACK_ACCESS: str = "GIT_TRACE_PACK_ACCESS"
    GIT_TRACE_SHALLOW: str = "GIT_TRACE_SHALLOW"
    GIT_TRACE_CURL: str = "GIT_TRACE_CURL"
    GIT_REDACT_COOKIES: str = "GIT_REDACT_COOKIES"
    GIT_CONFIG_NOSYSTEM: str = "GIT_CONFIG_NOSYSTEM"
    GIT_CONFIG_GLOBAL: str = "GIT_CONFIG_GLOBAL"
    GIT_ADVICE: str = "GIT_ADVICE"
    GIT_DIR: str = "GIT_DIR"
    GIT_WORK_TREE: str = "GIT_WORK_TREE"
    GIT_INDEX_FILE: str = "GIT_INDEX_FILE"
    GIT_OBJECT_DIRECTORY: str = "GIT_OBJECT_DIRECTORY"
    GIT_ALTERNATE_OBJECT_DIRECTORIES: str = "GIT_ALTERNATE_OBJECT_DIRECTORIES"
    GIT_TERMINAL_PROMPT: str = "GIT_TERMINAL_PROMPT"
    GIT_HTTP_USER_AGENT: str = "GIT_HTTP_USER_AGENT"
    HTTP_PROXY: str = "HTTP_PROXY"
    HTTPS_PROXY: str = "HTTPS_PROXY"
    ALL_PROXY: str = "ALL_PROXY"
    NO_PROXY: str = "NO_PROXY"
    GIT_NO_REPLACE_OBJECTS: str = "GIT_NO_REPLACE_OBJECTS"
    GIT_NAMESPACE: str = "GIT_NAMESPACE"
    GIT_SHALLOW_FILE: str = "GIT_SHALLOW_FILE"
    GIT_LITERAL_PATHSPECS: str = "GIT_LITERAL_PATHSPECS"
    GIT_GLOB_PATHSPECS: str = "GIT_GLOB_PATHSPECS"
    GIT_NOGLOB_PATHSPECS: str = "GIT_NOGLOB_PATHSPECS"
    GIT_ICASE_PATHSPECS: str = "GIT_ICASE_PATHSPECS"
    GIT_NO_LAZY_FETCH: str = "GIT_NO_LAZY_FETCH"
    GIT_OPTIONAL_LOCKS: str = "GIT_OPTIONAL_LOCKS"
    GIT_EXEC_PATH: str = "GIT_EXEC_PATH"
    GIT_ATTR_SOURCE: str = "GIT_ATTR_SOURCE"
    HOME: str = "HOME"
    GNUPGHOME: str = "GNUPGHOME"


GIT_ENV_VAR_NAMES: Final[GitEnvVarNames] = GitEnvVarNames()
"""
The names of the ``GitEnvVars`` keys. See ``GitEnvVarNames``.
"""
# endregion


# region GitProps
GIT_PROPS_WRONG_TYPE_MSG: Final[str] = "GitProps {param} must be a {expected}, not {actual}."
"""
Message of the ``TypeError`` raised when ``GitProps`` is given an argument of the wrong type.
"""


class GitProps:
    """
    Know what a ``Git`` will be run with, and the values derived from it.

    Reading props never runs git and never reads the process environment: everything is computed from what the props
    are given. Values that need git's own answer, like the repository's top level, stay commands.

    A ``GitProps`` is a snapshot: it copies what it is given, and gives out copies. Every read gives an equal value.
    Derived values are computed on their first read and cached. Concurrent first reads may compute a value twice, with
    equal results, so sharing a ``GitProps`` between threads is safe.

    Derived settings, like ``git_dir`` or ``bare``, tell what git will do with these options and env vars, as git
    2.53.0 reads them: main options in the order of ``opts_in_order()``, each one winning over its env var and over the
    options before it. They are ``None`` when these props don't decide them: git then takes them from the environment
    it inherits, which props never read, from its config files, or from its defaults. A relative path among them is
    relative to ``effective_dir``, as git reads it from there, and is joined to it, unresolved.

    Examples:

      * Options and env vars come back as given, without those that are ``None`` or ``Unset``:

        >>> from vt.utils.commons.commons.core_py import UNSET
        >>> _props = GitProps(
        ...     {"no_pager": True, "bare": None, "namespace": UNSET},
        ...     {"GIT_TRACE": True, "GIT_EDITOR": UNSET},
        ...     Path("repo"),
        ...     [{"no_pager": True}],
        ... )
        >>> _props.opts
        {'no_pager': True}
        >>> _props.envs
        {'GIT_TRACE': True}

      * The options one by one tell which came last, like ``-P`` after ``-p``:

        >>> _props = GitProps(
        ...     {"paginate": True, "no_pager": True}, {}, Path("repo"), [{"paginate": True}, {"no_pager": True}]
        ... )
        >>> _props.opts_in_order()
        [{'paginate': True}, {'no_pager': True}]

      * Changing what was given, or what came back, changes nothing in the props:

        >>> _opts: GitReadOpts = {"c": {"user.name": "Alice"}}
        >>> _props = GitProps(_opts, {}, Path("repo"), [_opts])
        >>> _opts["c"]["user.name"] = "Bob"
        >>> _props.opts["c"]["user.name"] = "Carol"
        >>> _props.opts_in_order()[0]["c"]["user.name"] = "Dave"
        >>> _props.opts, _props.opts_in_order()
        ({'c': {'user.name': 'Alice'}}, [{'c': {'user.name': 'Alice'}}])

      * With no ``-C``, commands run in the start directory:

        >>> GitProps({}, {}, Path("repo"), []).effective_dir == Path("repo")
        True

      * Each ``-C`` moves on from the one before it, and an empty one doesn't move:

        >>> _props = GitProps({"C": [Path("a"), Path(""), Path("b")]}, {}, Path("repo"), [])
        >>> _props.effective_dir == Path("repo", "a", "b")
        True

      * An absolute ``-C`` starts again from itself:

        >>> _elsewhere = Path.cwd() / "elsewhere"
        >>> GitProps({"C": [Path("a"), _elsewhere, Path("b")]}, {}, Path("repo"), []).effective_dir == _elsewhere / "b"
        True

      * A relative start directory gives a relative result, left unresolved:

        >>> GitProps({"C": [Path("..")]}, {}, Path("."), []).effective_dir == Path("..")
        True

      * Arguments of the wrong type are refused:

        >>> GitProps(["--no-pager"], {}, Path("repo"), [])
        Traceback (most recent call last):
        TypeError: GitProps opts must be a dict, not list.
        >>> GitProps({}, [], Path("repo"), [])
        Traceback (most recent call last):
        TypeError: GitProps envs must be a dict, not list.
        >>> GitProps({}, {}, "repo", [])
        Traceback (most recent call last):
        TypeError: GitProps start_dir must be a Path, not str.
        >>> GitProps({}, {}, Path("repo"), {"no_pager": True})
        Traceback (most recent call last):
        TypeError: GitProps opts_in_order must be a list, not dict.
        >>> GitProps({}, {}, Path("repo"), ["--no-pager"])
        Traceback (most recent call last):
        TypeError: GitProps opts_in_order[0] must be a dict, not str.
    """

    def __init__(
        self, opts: GitReadOpts, envs: GitEnvVars, start_dir: Path, opts_in_order: list[GitReadOpts]
    ) -> None:
        """
        Make the props of a ``Git`` from what it will be run with.

        Only checks the argument types and deep-copies ``opts``, ``envs`` and ``opts_in_order``. Nothing is derived
        here.

        :param opts: the main options git is given.
        :param envs: the git environment variables the ``Git`` sets.
        :param start_dir: the directory where the ``Git``'s commands start, before any ``-C``. ``Path(".")`` is the
            current working directory.
        :param opts_in_order: the same main options one by one, in the order git is given them, each as the
            ``GitReadOpts`` that it alone gives.
        :raises TypeError: when ``opts`` or ``envs`` is not a ``dict``, ``start_dir`` is not a ``Path``, or
            ``opts_in_order`` is not a ``list`` of ``dict``.
        """
        _require_type("opts", opts, dict)
        _require_type("envs", envs, dict)
        _require_type("start_dir", start_dir, Path)
        _require_type("opts_in_order", opts_in_order, list)
        for index, entry in enumerate(opts_in_order):
            _require_type(f"opts_in_order[{index}]", entry, dict)
        self._given_opts = _deep_copy(opts)
        self._given_envs = _deep_copy(envs)
        self._start_dir = start_dir
        self._given_opts_in_order = _deep_copy(opts_in_order)

    @property
    def opts(self) -> GitReadOpts:
        """
        Get the main options git is given, as given.

        Nothing is interpreted: what git makes of the options is left to git and to derived values like
        ``effective_dir``. An option given again holds its later value, every ``-C`` is kept in order, and ``-c`` and
        ``--config-env`` each hold their keys, a key given again holding its later value. Options that git would take
        as one setting, like ``-p`` and ``-P``, are both kept: ``opts_in_order()`` tells which came last. An override
        can't remove an option given as raw text, so it is still here. Options that are ``None`` or ``Unset`` are left
        out.

        Each read gives a new deep copy: changing it changes neither these props nor the ``Git``.

        :return: the main options, without those that are ``None`` or ``Unset``.
        """
        return _deep_copy(self._set_opts)

    def opts_in_order(self) -> list[GitReadOpts]:
        """
        Get the main options git is given one by one, in the order git is given them.

        Each one is the ``GitReadOpts`` that its option alone gives, so a later one tells which of two options came
        last, like ``-p`` and ``-P``, or a ``-c`` and a ``--config-env`` of the same key. Options that are ``None`` or
        ``Unset`` are left out.

        Each call gives new deep copies: changing them changes neither these props nor the ``Git``.

        :return: the main options one by one, in order.
        """
        return _deep_copy(self._set_opts_in_order)

    @property
    def envs(self) -> GitEnvVars:
        """
        Get the git environment variables the ``Git`` sets, after every override and raw variable is combined.

        Only variables named in ``GitEnvVars`` are included, each with the type that ``GitEnvVars`` declares for it,
        and only those the ``Git`` sets itself. Variables the process inherits are not. Variables that are ``None`` or
        ``Unset`` are left out.

        Each read gives a new deep copy: changing it changes neither these props nor the ``Git``.

        :return: the git environment variables, without those that are ``None`` or ``Unset``.
        """
        return _deep_copy(self._set_envs)

    @cached_property
    def effective_dir(self) -> Path:
        """
        Get the directory where every command of this git runs: the start directory, moved by each ``-C`` of ``opts``.

        Each ``-C`` is relative to the one before it, as git changes directory once per ``-C``, so an absolute one
        starts again from itself. An empty ``-C`` doesn't move it. With no ``-C`` it is the start directory. No
        environment variable moves it: ``GIT_DIR`` and ``GIT_WORK_TREE`` don't change where git starts.

        It is a path computation. It isn't checked to exist or to be a repository, it isn't the repository's top level
        (``git rev-parse --show-toplevel``), and it is returned as composed, not resolved. A relative result is
        relative to the current working directory.

        Computed on the first read, then cached.

        :return: the start directory joined with every ``-C``, in order.
        """
        cap_c = self._set_opts.get("C")
        if cap_c is None or isinstance(cap_c, Unset):
            return self._start_dir
        return self._start_dir.joinpath(*cap_c)

    # region derived repository settings
    @cached_property
    def git_dir(self) -> Path | None:
        """
        Get the repository directory git will use, as ``--git-dir``, ``GIT_DIR`` and ``--bare`` set it.

        A ``--git-dir`` wins over ``GIT_DIR`` and over the ones before it. A ``--bare`` sets the directory git is in at
        that point, after the ``-C`` options before it, but only if no directory is set yet, as git does
        (``setenv(GIT_DIR, cwd, 0)`` in ``git.c``). ``None`` leaves it to git to find the repository.

        Examples:

          * Nothing set leaves it to git:

            >>> GitProps({}, {}, Path("repo"), []).git_dir is None
            True

          * ``GIT_DIR`` and ``--git-dir`` are relative to ``effective_dir``, and the option wins:

            >>> GitProps({}, {"GIT_DIR": Path("a.git")}, Path("repo"), []).git_dir == Path("repo", "a.git")
            True

            >>> _props = GitProps(
            ...     {"git_dir": Path("b.git")}, {"GIT_DIR": Path("a.git")}, Path("repo"), [{"git_dir": Path("b.git")}]
            ... )
            >>> _props.git_dir == Path("repo", "b.git")
            True

          * ``--bare`` sets the directory git is in at that point, unless one is set already:

            >>> _in_order: list[GitReadOpts] = [{"C": [Path("a")]}, {"bare": True}, {"C": [Path("b")]}]
            >>> GitProps({"C": [Path("a"), Path("b")], "bare": True}, {}, Path("repo"), _in_order).git_dir == Path(
            ...     "repo", "a"
            ... )
            True

            >>> _props = GitProps({"bare": True}, {"GIT_DIR": Path("a.git")}, Path("repo"), [{"bare": True}])
            >>> _props.git_dir == Path("repo", "a.git")
            True

        :return: the repository directory, or ``None`` when these props don't set it.
        """
        env = self._env(GIT_ENV_VAR_NAMES.GIT_DIR)
        git_dir = None if env is None else self.effective_dir / env
        cwd = self._start_dir
        for entry in self._entries():
            if GIT_READ_OPT_NAMES.C in entry:
                cwd = cwd.joinpath(*entry[GIT_READ_OPT_NAMES.C])
            elif GIT_READ_OPT_NAMES.git_dir in entry:
                git_dir = self.effective_dir / entry[GIT_READ_OPT_NAMES.git_dir]
            elif entry.get(GIT_READ_OPT_NAMES.bare) is True and git_dir is None:
                git_dir = cwd
        return git_dir

    @cached_property
    def work_tree(self) -> Path | None:
        """
        Get the working tree git will use, as ``--work-tree`` and ``GIT_WORK_TREE`` set it.

        A ``--work-tree`` wins over ``GIT_WORK_TREE`` and over the ones before it. ``None`` leaves it to git: the
        ``core.worktree`` config, or the directory around the repository.

        Examples:

          * Nothing set leaves it to git:

            >>> GitProps({}, {}, Path("repo"), []).work_tree is None
            True

          * ``GIT_WORK_TREE`` and ``--work-tree`` are relative to ``effective_dir``, and the option wins:

            >>> GitProps({}, {"GIT_WORK_TREE": Path("a")}, Path("repo"), []).work_tree == Path("repo", "a")
            True

            >>> _props = GitProps(
            ...     {"work_tree": Path("b")}, {"GIT_WORK_TREE": Path("a")}, Path("repo"), [{"work_tree": Path("b")}]
            ... )
            >>> _props.work_tree == Path("repo", "b")
            True

        :return: the working tree, or ``None`` when these props don't set it.
        """
        work_tree = self._last(GIT_ENV_VAR_NAMES.GIT_WORK_TREE, GIT_READ_OPT_NAMES.work_tree)
        return None if work_tree is None else self.effective_dir / work_tree

    @cached_property
    def bare(self) -> Literal[True] | None:
        """
        Tell whether git will treat the repository as bare: ``True`` when a ``--bare`` is given.

        Nothing these props hold makes git treat a repository as not bare, so ``None`` leaves it to git: the
        ``core.bare`` config, or whether the repository has a working tree.

        Examples:

          * ``--bare`` makes it bare, and nothing else decides it:

            >>> GitProps({"bare": True}, {}, Path("repo"), [{"bare": True}]).bare
            True

            >>> GitProps({}, {"GIT_WORK_TREE": Path("a")}, Path("repo"), []).bare is None
            True

        :return: ``True``, or ``None`` when these props don't decide it.
        """
        return True if any(entry.get(GIT_READ_OPT_NAMES.bare) is True for entry in self._entries()) else None

    @cached_property
    def namespace(self) -> str | None:
        """
        Get the namespace git will work in, as ``--namespace`` and ``GIT_NAMESPACE`` set it.

        A ``--namespace`` wins over ``GIT_NAMESPACE`` and over the ones before it. It is returned as given: git turns
        ``a/b`` into ``refs/namespaces/a/refs/namespaces/b/``. ``None`` leaves it to the environment git inherits,
        without which git uses no namespace.

        Examples:

          * Nothing set, an env var, and an option that wins over it:

            >>> GitProps({}, {}, Path("repo"), []).namespace is None
            True

            >>> GitProps({}, {"GIT_NAMESPACE": "a"}, Path("repo"), []).namespace
            'a'

            >>> GitProps({"namespace": "b"}, {"GIT_NAMESPACE": "a"}, Path("repo"), [{"namespace": "b"}]).namespace
            'b'

        :return: the namespace, or ``None`` when these props don't set it.
        """
        return self._last(GIT_ENV_VAR_NAMES.GIT_NAMESPACE, GIT_READ_OPT_NAMES.namespace)

    @cached_property
    def shallow_file(self) -> Path | None:
        """
        Get the file git will read the repository's shallow commits from, as ``--shallow-file`` and
        ``GIT_SHALLOW_FILE`` set it.

        A ``--shallow-file`` wins over ``GIT_SHALLOW_FILE``, as git reads the env var only when no option set the file,
        and over the ones before it. ``None`` leaves it to git: the repository's own ``shallow`` file.

        Examples:

          * An env var, and an option that wins over it, both relative to ``effective_dir``:

            >>> GitProps({}, {"GIT_SHALLOW_FILE": Path("s")}, Path("repo"), []).shallow_file == Path("repo", "s")
            True

            >>> _opts: GitReadOpts = {"shallow_file": Path("t")}
            >>> GitProps(_opts, {"GIT_SHALLOW_FILE": Path("s")}, Path("repo"), [_opts]).shallow_file == Path("repo", "t")
            True

          * Nothing set leaves it to git:

            >>> GitProps({}, {}, Path("repo"), []).shallow_file is None
            True

        :return: the shallow file, or ``None`` when these props don't set it.
        """
        shallow_file = self._last(GIT_ENV_VAR_NAMES.GIT_SHALLOW_FILE, GIT_READ_OPT_NAMES.shallow_file)
        return None if shallow_file is None else self.effective_dir / shallow_file

    # endregion

    # region derived pager settings
    @cached_property
    def paginate(self) -> bool | None:
        """
        Tell whether git will page its output, as ``-p`` (``--paginate``) and ``-P`` (``--no-pager``) set it.

        The last of them wins, as both set one switch in git. ``None`` leaves it to git: the ``pager.<cmd>`` config,
        or the command's own default. Either way, git pages only when its output goes to a terminal.

        Examples:

          * The last of ``-p`` and ``-P`` wins:

            >>> _in_order: list[GitReadOpts] = [{"paginate": True}, {"no_pager": True}]
            >>> GitProps({"paginate": True, "no_pager": True}, {}, Path("repo"), _in_order).paginate
            False

            >>> GitProps({"paginate": True}, {}, Path("repo"), [{"paginate": True}]).paginate
            True

          * Neither leaves it to git:

            >>> GitProps({}, {}, Path("repo"), []).paginate is None
            True

        :return: whether git pages, or ``None`` when these props don't decide it.
        """
        paginate: bool | None = None
        for entry in self._entries():
            if entry.get(GIT_READ_OPT_NAMES.paginate) is True:
                paginate = True
            elif entry.get(GIT_READ_OPT_NAMES.no_pager) is True:
                paginate = False
        return paginate

    @cached_property
    def pager(self) -> str | None:
        """
        Get the pager command git will run when it pages, as ``GIT_PAGER`` and ``core.pager`` set it.

        ``GIT_PAGER`` wins. Otherwise the last ``core.pager`` among ``-c`` and ``--config-env`` sets it, its name read
        in any case, as git's config names are. ``--config-env`` takes it from the env var it names, so only one these
        props hold counts. It is returned as given: git takes an empty one or ``cat`` for no pager (``git_pager()`` in
        ``pager.c``). ``None`` leaves it to git: ``core.pager`` in its config files, then ``PAGER``, then its default.

        Examples:

          * ``GIT_PAGER`` wins over ``core.pager``:

            >>> _opts: GitReadOpts = {"c": {"core.pager": "more"}}
            >>> GitProps(_opts, {"GIT_PAGER": "less -R"}, Path("repo"), [_opts]).pager
            'less -R'

          * The last ``core.pager`` sets it, by ``-c`` or by ``--config-env``:

            >>> _in_order: list[GitReadOpts] = [{"c": {"core.pager": "more"}}, {"c": {"Core.Pager": "most"}}]
            >>> GitProps({"c": {"core.pager": "more", "Core.Pager": "most"}}, {}, Path("repo"), _in_order).pager
            'most'

            >>> _opts = {"config_env": {"core.pager": "GIT_EDITOR"}}
            >>> GitProps(_opts, {"GIT_EDITOR": "vi"}, Path("repo"), [_opts]).pager
            'vi'

          * Nothing set leaves it to git:

            >>> GitProps({}, {}, Path("repo"), []).pager is None
            True

        :return: the pager command, or ``None`` when these props don't set it.
        """
        git_pager = self._env(GIT_ENV_VAR_NAMES.GIT_PAGER)
        if git_pager is not None:
            return cast(str, git_pager)
        pager: str | None = None
        for entry in self._entries():
            for key, value in entry.get(GIT_READ_OPT_NAMES.c, {}).items():
                if key.lower() == _CORE_PAGER:
                    pager = value if isinstance(value, str) else None
            for key, env_name in entry.get(GIT_READ_OPT_NAMES.config_env, {}).items():
                if key.lower() == _CORE_PAGER:
                    env_value = self._env(env_name)
                    pager = env_value if isinstance(env_value, str) else None
        return pager

    # region derived pathspec settings
    @cached_property
    def literal_pathspecs(self) -> bool | None:
        """
        Tell whether git will take every pathspec literally, as ``--literal-pathspecs``, ``--no-literal-pathspecs`` and
        ``GIT_LITERAL_PATHSPECS`` set it.

        The last of the two options wins over the env var. git refuses it together with any other of the pathspec
        settings below. ``None`` leaves it to the environment git inherits, without which it is off.

        Examples:

          * Nothing set, the env var, and the options that win over it:

            >>> GitProps({}, {}, Path("repo"), []).literal_pathspecs is None
            True

            >>> GitProps({}, {"GIT_LITERAL_PATHSPECS": 1}, Path("repo"), []).literal_pathspecs
            True

            >>> _opts: GitReadOpts = {"no_literal_pathspecs": True}
            >>> GitProps(_opts, {"GIT_LITERAL_PATHSPECS": 1}, Path("repo"), [_opts]).literal_pathspecs
            False

            >>> _in_order: list[GitReadOpts] = [{"no_literal_pathspecs": True}, {"literal_pathspecs": True}]
            >>> _opts = {"no_literal_pathspecs": True, "literal_pathspecs": True}
            >>> GitProps(_opts, {}, Path("repo"), _in_order).literal_pathspecs
            True

        :return: whether it is on, or ``None`` when these props don't decide it.
        """
        return self._flag(
            GIT_ENV_VAR_NAMES.GIT_LITERAL_PATHSPECS,
            {GIT_READ_OPT_NAMES.literal_pathspecs: True, GIT_READ_OPT_NAMES.no_literal_pathspecs: False},
        )

    @cached_property
    def glob_pathspecs(self) -> bool | None:
        """
        Tell whether git will take every pathspec as a glob, as ``--glob-pathspecs`` and ``GIT_GLOB_PATHSPECS`` set it.

        The option wins over the env var. git refuses it together with ``noglob_pathspecs`` or ``literal_pathspecs``.
        ``None`` leaves it to the environment git inherits, without which it is off.

        Examples:

          * Nothing set, the env var, and the option that wins over it:

            >>> GitProps({}, {}, Path("repo"), []).glob_pathspecs is None
            True

            >>> GitProps({}, {"GIT_GLOB_PATHSPECS": False}, Path("repo"), []).glob_pathspecs
            False

            >>> _opts: GitReadOpts = {"glob_pathspecs": True}
            >>> GitProps(_opts, {"GIT_GLOB_PATHSPECS": 0}, Path("repo"), [_opts]).glob_pathspecs
            True

        :return: whether it is on, or ``None`` when these props don't decide it.
        """
        return self._flag(GIT_ENV_VAR_NAMES.GIT_GLOB_PATHSPECS, {GIT_READ_OPT_NAMES.glob_pathspecs: True})

    @cached_property
    def noglob_pathspecs(self) -> bool | None:
        """
        Tell whether git will take every pathspec literally but for its magic, as ``--noglob-pathspecs`` and
        ``GIT_NOGLOB_PATHSPECS`` set it.

        The option wins over the env var. git refuses it together with ``glob_pathspecs`` or ``literal_pathspecs``.
        ``None`` leaves it to the environment git inherits, without which it is off.

        Examples:

          * Nothing set, and the env var:

            >>> GitProps({}, {}, Path("repo"), []).noglob_pathspecs is None
            True

            >>> GitProps({}, {"GIT_NOGLOB_PATHSPECS": True}, Path("repo"), []).noglob_pathspecs
            True

        :return: whether it is on, or ``None`` when these props don't decide it.
        """
        return self._flag(GIT_ENV_VAR_NAMES.GIT_NOGLOB_PATHSPECS, {GIT_READ_OPT_NAMES.noglob_pathspecs: True})

    @cached_property
    def icase_pathspecs(self) -> bool | None:
        """
        Tell whether git will match every pathspec in any case, as ``--icase-pathspecs`` and ``GIT_ICASE_PATHSPECS``
        set it.

        The option wins over the env var. git refuses it together with ``literal_pathspecs``. ``None`` leaves it to
        the environment git inherits, without which it is off.

        Examples:

          * Nothing set, and the option:

            >>> GitProps({}, {}, Path("repo"), []).icase_pathspecs is None
            True

            >>> GitProps({"icase_pathspecs": True}, {}, Path("repo"), [{"icase_pathspecs": True}]).icase_pathspecs
            True

        :return: whether it is on, or ``None`` when these props don't decide it.
        """
        return self._flag(GIT_ENV_VAR_NAMES.GIT_ICASE_PATHSPECS, {GIT_READ_OPT_NAMES.icase_pathspecs: True})

    # region derived behaviour settings
    @cached_property
    def replace_objects(self) -> Literal[False] | None:
        """
        Tell whether git will use replacement refs: ``False`` when ``--no-replace-objects`` or
        ``GIT_NO_REPLACE_OBJECTS`` is given.

        git turns them off for ``GIT_NO_REPLACE_OBJECTS`` with any value, even ``0`` or ``false``, as it only checks
        that it is set (``setup.c`` in git 2.53.0). Nothing these props hold turns them on, so ``None`` leaves it to
        git: the ``core.useReplaceRefs`` config, or its default.

        Examples:

          * The option, or the env var with any value, turns them off:

            >>> GitProps({"no_replace_objects": True}, {}, Path("repo"), [{"no_replace_objects": True}]).replace_objects
            False

            >>> GitProps({}, {"GIT_NO_REPLACE_OBJECTS": False}, Path("repo"), []).replace_objects
            False

          * Neither leaves it to git:

            >>> GitProps({}, {}, Path("repo"), []).replace_objects is None
            True

        :return: ``False``, or ``None`` when these props don't decide it.
        """
        off = self._env(GIT_ENV_VAR_NAMES.GIT_NO_REPLACE_OBJECTS) is not None or any(
            entry.get(GIT_READ_OPT_NAMES.no_replace_objects) is True for entry in self._entries()
        )
        return False if off else None

    @cached_property
    def lazy_fetch(self) -> bool | None:
        """
        Tell whether git will fetch missing objects from a promisor remote on demand, as ``--no-lazy-fetch`` and
        ``GIT_NO_LAZY_FETCH`` set it.

        The option turns it off and wins over the env var, which turns it off when true. ``None`` leaves it to the
        environment git inherits, without which it is on.

        Examples:

          * Nothing set, the env var either way, and the option that wins over it:

            >>> GitProps({}, {}, Path("repo"), []).lazy_fetch is None
            True

            >>> GitProps({}, {"GIT_NO_LAZY_FETCH": 1}, Path("repo"), []).lazy_fetch
            False

            >>> GitProps({}, {"GIT_NO_LAZY_FETCH": 0}, Path("repo"), []).lazy_fetch
            True

            >>> _opts: GitReadOpts = {"no_lazy_fetch": True}
            >>> GitProps(_opts, {"GIT_NO_LAZY_FETCH": 0}, Path("repo"), [_opts]).lazy_fetch
            False

        :return: whether it is on, or ``None`` when these props don't decide it.
        """
        no_lazy_fetch = self._flag(GIT_ENV_VAR_NAMES.GIT_NO_LAZY_FETCH, {GIT_READ_OPT_NAMES.no_lazy_fetch: True})
        return None if no_lazy_fetch is None else not no_lazy_fetch

    @cached_property
    def optional_locks(self) -> bool | None:
        """
        Tell whether git will take the locks that are optional, as ``--no-optional-locks`` and ``GIT_OPTIONAL_LOCKS``
        set it.

        The option turns them off and wins over the env var. ``None`` leaves it to the environment git inherits,
        without which they are on.

        Examples:

          * Nothing set, the env var, and the option that wins over it:

            >>> GitProps({}, {}, Path("repo"), []).optional_locks is None
            True

            >>> GitProps({}, {"GIT_OPTIONAL_LOCKS": 0}, Path("repo"), []).optional_locks
            False

            >>> _opts: GitReadOpts = {"no_optional_locks": True}
            >>> GitProps(_opts, {"GIT_OPTIONAL_LOCKS": 1}, Path("repo"), [_opts]).optional_locks
            False

        :return: whether they are on, or ``None`` when these props don't decide it.
        """
        return self._flag(GIT_ENV_VAR_NAMES.GIT_OPTIONAL_LOCKS, {GIT_READ_OPT_NAMES.no_optional_locks: False})

    @cached_property
    def advice(self) -> bool | None:
        """
        Tell whether git will show advice at all, as ``--no-advice`` and ``GIT_ADVICE`` set it.

        The option turns it off and wins over the env var. Each piece of advice also has its own ``advice.*`` config,
        which this doesn't read. ``None`` leaves it to the environment git inherits, without which it is on.

        Examples:

          * Nothing set, the env var, and the option that wins over it:

            >>> GitProps({}, {}, Path("repo"), []).advice is None
            True

            >>> GitProps({}, {"GIT_ADVICE": 0}, Path("repo"), []).advice
            False

            >>> GitProps({"no_advice": True}, {"GIT_ADVICE": True}, Path("repo"), [{"no_advice": True}]).advice
            False

        :return: whether it is on, or ``None`` when these props don't decide it.
        """
        return self._flag(GIT_ENV_VAR_NAMES.GIT_ADVICE, {GIT_READ_OPT_NAMES.no_advice: False})

    @cached_property
    def exec_path(self) -> Path | None:
        """
        Get the directory git will run its programs (git-core executables) from, as ``--exec-path=<path>`` and
        ``GIT_EXEC_PATH`` set it.

        The last option wins over the env var. A relative one is relative to ``effective_dir``. ``None`` leaves it to
        the environment git inherits, then to the directory git was built for, which ``Git.exec_path()`` asks git for.

        Examples:

          * The env var, and the option that wins over it:

            >>> GitProps({}, {"GIT_EXEC_PATH": Path("a")}, Path("repo"), []).exec_path == Path("repo", "a")
            True

            >>> _opts: GitReadOpts = {"exec_path": Path("b")}
            >>> GitProps(_opts, {"GIT_EXEC_PATH": Path("a")}, Path("repo"), [_opts]).exec_path == Path("repo", "b")
            True

          * Nothing set leaves it to git:

            >>> GitProps({}, {}, Path("repo"), []).exec_path is None
            True

        :return: the directory, or ``None`` when these props don't set it.
        """
        exec_path = self._last(GIT_ENV_VAR_NAMES.GIT_EXEC_PATH, GIT_READ_OPT_NAMES.exec_path)
        return None if exec_path is None else self.effective_dir / exec_path

    @cached_property
    def attr_source(self) -> str | None:
        """
        Get the tree-ish git will read gitattributes from, as ``--attr-source`` and ``GIT_ATTR_SOURCE`` set it.

        The last option wins over the env var. It is returned as given. ``None`` leaves it to git: the ``attr.tree``
        config, or else the working tree.

        Examples:

          * Nothing set, the env var, and the option that wins over it:

            >>> GitProps({}, {}, Path("repo"), []).attr_source is None
            True

            >>> GitProps({}, {"GIT_ATTR_SOURCE": "HEAD"}, Path("repo"), []).attr_source
            'HEAD'

            >>> _opts: GitReadOpts = {"attr_source": "main"}
            >>> GitProps(_opts, {"GIT_ATTR_SOURCE": "HEAD"}, Path("repo"), [_opts]).attr_source
            'main'

        :return: the tree-ish, or ``None`` when these props don't set it.
        """
        return self._last(GIT_ENV_VAR_NAMES.GIT_ATTR_SOURCE, GIT_READ_OPT_NAMES.attr_source)

    # endregion

    def _entries(self) -> list[Mapping[str, Any]]:
        """
        Get the options one by one, in order, by their field names.
        """
        return cast(list[Mapping[str, Any]], self._set_opts_in_order)

    def _env(self, name: str) -> Any:
        """
        Get the value of the env var ``name`` that these props hold, or ``None``.
        """
        return cast(Mapping[str, Any], self._set_envs).get(name)

    def _flag(self, env: str, sets: Mapping[str, bool]) -> bool | None:
        """
        Get the value that git ends up with for a switch that the env var ``env`` and the main options ``sets`` set:
        each option in ``sets`` sets it to its value, the last one winning, or else the env var, read as a boolean, as
        git does, or else ``None``.
        """
        env_value = self._env(env)
        value = None if env_value is None else bool(env_value)
        for entry in self._entries():
            for field, to in sets.items():
                if entry.get(field) is True:
                    value = to
        return value

    def _last(self, env: str, field: str) -> Any:
        """
        Get the value that git ends up with for a setting that the env var ``env`` and the main option ``field`` both
        set: the last option, or else the env var, or else ``None``.
        """
        value = self._env(env)
        for entry in self._entries():
            if field in entry:
                value = entry[field]
        return value

    @cached_property
    def _set_opts(self) -> GitReadOpts:
        """
        Get the given options without those that are ``None`` or ``Unset``, computed once.
        """
        return cast(GitReadOpts, _without_unset(self._given_opts))

    @cached_property
    def _set_opts_in_order(self) -> list[GitReadOpts]:
        """
        Get the given options one by one without those that are ``None`` or ``Unset``, computed once.
        """
        entries = (_without_unset(entry) for entry in self._given_opts_in_order)
        return [cast(GitReadOpts, entry) for entry in entries if entry]

    @cached_property
    def _set_envs(self) -> GitEnvVars:
        """
        Get the given env vars without those that are ``None`` or ``Unset``, computed once.
        """
        return cast(GitEnvVars, _without_unset(self._given_envs))


_CORE_PAGER: Final[str] = "core.pager"
"""
The config name of git's pager command, in lower case, as git compares config names in any case.
"""


def _require_type(param: str, value: object, expected: type) -> None:
    """
    Refuse a ``GitProps`` argument that is not of the ``expected`` type.

    :raises TypeError: when ``value`` is not an instance of ``expected``.
    """
    if not isinstance(value, expected):
        raise TypeError(
            GIT_PROPS_WRONG_TYPE_MSG.format(param=param, expected=expected.__name__, actual=type(value).__name__)
        )


def _deep_copy[T](value: T) -> T:
    """
    Get a deep copy of ``value`` that keeps ``UNSET`` itself, as ``Unset`` values are told apart by identity.
    """
    return copy.deepcopy(value, {id(UNSET): UNSET})


def _without_unset(values: Any) -> dict[str, Any]:
    """
    Get a copy of ``values`` without the keys whose value is ``None`` or ``Unset``.
    """
    return {key: value for key, value in values.items() if not_none_not_unset(value)}


# endregion

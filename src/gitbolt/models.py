#!/usr/bin/env python3
# coding=utf-8

"""
models and datatypes related to git and git subcommands.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import TypedDict, Sequence, Literal

from vt.utils.commons.commons.core_py import Unset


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

    Each one has the effect of the main option named in its docstring, which ``GitOpts`` holds. ``GIT_DIR`` and
    ``GIT_WORK_TREE`` mirror main options too, but stay in ``GitRepoEnvVars``, as git documents them with the
    repository.
    """

    GIT_NO_REPLACE_OBJECTS: Literal[1] | bool | Unset
    """
    Ignore replacement refs when looking up objects, as ``--no-replace-objects`` (``GitOpts.no_replace_objects``) does.

    `Documented <https://git-scm.com/docs/git#Documentation/git.txt-codeGITNOREPLACEOBJECTScode>`_.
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

    Specify the number of digits for abbreviated object names (SHA1).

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

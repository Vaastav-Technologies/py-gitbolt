#!/usr/bin/env python3
# coding=utf-8

"""
Utility functions related to processors specific to git commands using subprocess.
"""

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, Final, cast

from vt.utils.commons.commons.core_py import is_unset, not_none_not_unset, Unset

from gitbolt.exceptions import GitUnreadablePropsException
from gitbolt.models import GitOpts
from gitbolt.subprocess.constants import (
    GIT_MAIN_OPT_CLI_ALIASES,
    GIT_MAIN_OPT_CLI_NAMES,
    GIT_MAIN_OPT_EQUALS_VALUE_FIELDS,
    GIT_MAIN_OPT_FLAG_FIELDS,
    GIT_MAIN_OPT_SEPARATE_VALUE_FIELDS,
    GIT_MAIN_OPT_SHALLOW_FILE,
)


def git_main_cmd_repeating_flag_args(
    val: Sequence[Path] | Unset | None, cmd_flag: str
) -> list[str]:
    """
    Returns a flattened list of repeating flags and values.

    Used for flags like `-C` which may be repeated with multiple values.

    Args:
        val: A list of values to apply with the flag.
        cmd_flag: The flag to apply to each value.

    Returns:
        A flattened list like ['-C', 'repo1', '-C', 'repo2']

    Examples:
        >>> git_main_cmd_repeating_flag_args([Path("repo1"), Path("repo2")], "-C")
        ['-C', 'repo1', '-C', 'repo2']

        >>> git_main_cmd_repeating_flag_args([], "-C")
        []

        >>> from vt.utils.commons.commons.core_py import UNSET
        >>> git_main_cmd_repeating_flag_args([Path("repo1"), UNSET, Path("repo2")], "-C")
        ['-C', 'repo1', '-C', 'repo2']

        >>> git_main_cmd_repeating_flag_args(None, "-C")
        []

        >>> git_main_cmd_repeating_flag_args(UNSET, "-C")
        []
    """
    if not_none_not_unset(val):
        return [
            item
            for entry in val
            if not is_unset(entry)
            for item in [cmd_flag, str(entry)]
        ]
    return []


def git_main_cmd_dict_flag_args(
    val: dict[str, str | bool | None | Unset] | None | Unset, cmd_flag: str
) -> list[str]:
    """
    Converts a dictionary into flag pairs used by commands like `-c key=value`.

    - `True` or `None` => `-c key`
    - `False` => `-c key=`
    - `UNSET` keys are skipped

    Args:
        val: Dictionary of key-value pairs.
        cmd_flag: The flag to apply.

    Returns:
        A list of CLI arguments.

    Examples:
        >>> git_main_cmd_dict_flag_args({"foo.bar": "baz"}, "-c")
        ['-c', 'foo.bar=baz']

        >>> git_main_cmd_dict_flag_args({"foo.bar": ""}, "-c")
        ['-c', 'foo.bar=']

        >>> git_main_cmd_dict_flag_args({"foo.bar": True}, "-c")
        ['-c', 'foo.bar']

        >>> git_main_cmd_dict_flag_args({"foo.bar": False}, "-c")
        ['-c', 'foo.bar=']

        >>> git_main_cmd_dict_flag_args({"foo.bar": None}, "-c")
        ['-c', 'foo.bar']

        >>> from vt.utils.commons.commons.core_py import UNSET
        >>> git_main_cmd_dict_flag_args({"foo.bar": UNSET}, "-c")
        []

        >>> git_main_cmd_dict_flag_args({
        ...     "a.b": "x", "c.d": "", "e.f": True, "g.h": False, "i.j": None
        ... }, "-c")
        ['-c', 'a.b=x', '-c', 'c.d=', '-c', 'e.f', '-c', 'g.h=', '-c', 'i.j']

        >>> git_main_cmd_dict_flag_args(None, "-c")
        []

        >>> git_main_cmd_dict_flag_args(UNSET, "-c")
        []

        >>> git_main_cmd_dict_flag_args({}, "-c")
        []
    """
    if not_none_not_unset(val):
        args = []
        for k, v in val.items():
            if is_unset(v):
                continue
            if v is True or v is None:
                args += [cmd_flag, k]
            elif v is False:
                args += [cmd_flag, f"{k}="]
            else:
                args += [cmd_flag, f"{k}={v}"]
        return args
    return []


def git_main_cmd_simple_flag_args(val: bool | Unset | None, cmd_flag: str) -> list[str]:
    """
    Returns a single flag if the value is set and truthy.

    Args:
        val: A boolean-like value.
        cmd_flag: The flag to apply.

    Returns:
        A list with just the flag, or empty.

    Examples:
        >>> git_main_cmd_simple_flag_args(True, "--no-pager")
        ['--no-pager']

        >>> git_main_cmd_simple_flag_args(False, "--no-pager")
        []

        >>> git_main_cmd_simple_flag_args(None, "--no-pager")
        []

        >>> from vt.utils.commons.commons.core_py import UNSET
        >>> git_main_cmd_simple_flag_args(UNSET, "--no-pager")
        []
    """
    if not_none_not_unset(val):
        return [cmd_flag] if val else []
    else:
        return []


def git_main_cmd_pair_flag_args(val: Any, cmd_flag: str) -> list[str]:
    """
    Returns a flag and value pair, or nothing if not set.

    Args:
        val: The value to attach to the flag.
        cmd_flag: The flag name.

    Returns:
        A list like ['--namespace', 'foo'] or []

    Examples:
        >>> git_main_cmd_pair_flag_args("foo", "--namespace")
        ['--namespace', 'foo']

        >>> git_main_cmd_pair_flag_args(Path("repo"), "--namespace")
        ['--namespace', 'repo']

        >>> git_main_cmd_pair_flag_args(None, "--namespace")
        []

        >>> from vt.utils.commons.commons.core_py import UNSET
        >>> git_main_cmd_pair_flag_args(UNSET, "--namespace")
        []
    """
    return [cmd_flag, str(val)] if not_none_not_unset(val) else []


GIT_MAIN_OPTS_WITH_VALUE: frozenset[str] = frozenset(
    {GIT_MAIN_OPT_CLI_NAMES[field] for field in GIT_MAIN_OPT_SEPARATE_VALUE_FIELDS} | {GIT_MAIN_OPT_SHALLOW_FILE}
)
"""
The main git options that take their value as the next argument, as git 2.53.0's ``handle_options()`` (``git.c``)
reads them. The argument after one of them is its value, even when it looks like an option: ``-c -C`` sets the config
key ``-C``. Options that only take a value after ``=`` (``--exec-path=``, ``--list-cmds=``) aren't in it.
"""


def git_main_opts_cap_c_indices(main_opts: Sequence[str]) -> list[int]:
    """
    Get the index of each ``-C`` option in git's main options, skipping the values of the options that take one.

    A ``-C`` that is the value of another option (``-c -C``, ``--namespace -C``) isn't an option, and a trailing ``-C``
    with no value is left to git to refuse, so neither is given.

    Examples:

      * No ``-C`` gives no index:

        >>> git_main_opts_cap_c_indices(["--no-pager"])
        []

      * Each ``-C`` with its value is given:

        >>> git_main_opts_cap_c_indices(["-C", "a", "--no-pager", "-C", "b"])
        [0, 3]

      * A ``-C`` that is another option's value isn't an option:

        >>> git_main_opts_cap_c_indices(["-c", "-C", "-C", "x"])
        [2]

        >>> git_main_opts_cap_c_indices(["--namespace", "-C"])
        []

      * A ``-C`` that is the value of a ``-C`` is a directory:

        >>> git_main_opts_cap_c_indices(["-C", "-C", "-C", "x"])
        [0, 2]

      * A trailing ``-C`` has no value, so it isn't given:

        >>> git_main_opts_cap_c_indices(["--no-pager", "-C"])
        []

    :param main_opts: git's main options, as on the command line.
    :return: the indices of the ``-C`` options that have a value, in order.
    """
    indices: list[int] = []
    i = 0
    while i < len(main_opts):
        opt = main_opts[i]
        has_value = i + 1 < len(main_opts)
        if opt == GIT_MAIN_OPT_CLI_NAMES["C"] and has_value:
            indices.append(i)
        i += 2 if opt in GIT_MAIN_OPTS_WITH_VALUE else 1
    return indices


def git_main_opts_has_cap_c(main_opts: Sequence[str]) -> bool:
    """
    Tell whether git's main options have a ``-C`` option with a value.

    A ``-C`` that is another option's value, or a trailing one, doesn't count (see
    ``git_main_opts_cap_c_indices()``).

    Examples:

      * A ``-C`` with its value counts:

        >>> git_main_opts_has_cap_c(["--no-pager", "-C", "a"])
        True

      * A ``-C`` that is another option's value doesn't count:

        >>> git_main_opts_has_cap_c(["-c", "-C"])
        False

      * No options have no ``-C``:

        >>> git_main_opts_has_cap_c([])
        False

    :param main_opts: git's main options, as on the command line.
    :return: ``True`` if one of the options is a ``-C`` with a value.
    """
    return bool(git_main_opts_cap_c_indices(main_opts))


def git_main_opts_clean_cap_c(main_opts: list[str]) -> list[str]:
    """
    Remove each ``-C`` option and its value from git's main options.

    A ``-C`` that is another option's value stays, as the value of that option. A trailing ``-C`` with no value stays
    too, so that git reports it. The given list isn't changed.

    Examples:

      * Options without a ``-C`` stay as they are:

        >>> git_main_opts_clean_cap_c([])
        []

        >>> git_main_opts_clean_cap_c(["--no-pager"])
        ['--no-pager']

      * Each ``-C`` goes with its value, wherever it is:

        >>> git_main_opts_clean_cap_c(["-C", "/root", "-C", "dir", "--no-pager", "-C", "file"])
        ['--no-pager']

      * A ``-C`` that is another option's value stays with that option:

        >>> git_main_opts_clean_cap_c(["-c", "-C", "-C", "x"])
        ['-c', '-C']

        >>> git_main_opts_clean_cap_c(["--namespace", "-C", "-C", "x", "--no-pager"])
        ['--namespace', '-C', '--no-pager']

      * A trailing ``-C`` stays, for git to refuse:

        >>> git_main_opts_clean_cap_c(["-C", "a", "-C"])
        ['-C']

    :param main_opts: git's main options, as on the command line.
    :return: a new list of the options without the ``-C`` options and their values.
    """
    removed: set[int] = set()
    for index in git_main_opts_cap_c_indices(main_opts):
        removed.update((index, index + 1))
    return [opt for i, opt in enumerate(main_opts) if i not in removed]


# region parse_git_main_opts

UNREADABLE_NOT_AN_OPTION: Final[str] = (
    "git takes it for the subcommand, not for a main option"
)
UNREADABLE_UNKNOWN_OPTION: Final[str] = "git has no such main option"
UNREADABLE_NO_FIELD: Final[str] = "GitOpts has no field for it"
UNREADABLE_MISSING_VALUE: Final[str] = "it takes a value, and none is given"
UNREADABLE_PRINTS_AND_EXITS: Final[str] = (
    "git prints a value and exits on it, without running the subcommand"
)
UNREADABLE_CONFIG_ENV: Final[str] = "git needs <name>=<envvar>, with an env var name"
"""
The reasons ``parse_git_main_opts()`` gives to ``GitUnreadablePropsException``.
"""

GIT_MAIN_OPTS_WITH_EQUALS_VALUE: frozenset[str] = frozenset(
    GIT_MAIN_OPT_CLI_NAMES[field] for field in GIT_MAIN_OPT_EQUALS_VALUE_FIELDS
)
"""
The main git options that take their value after ``=`` (``--git-dir=<path>``), as git 2.53.0's ``handle_options()``
reads them.
"""

GIT_MAIN_OPT_NO_LITERAL_PATHSPECS: Final[str] = "--no-literal-pathspecs"
"""
The main option that turns off ``--literal-pathspecs``. ``GitOpts`` has no field of its own for it.
"""

_FIELD_OF_NAME: Final[Mapping[str, str]] = {
    **{name: field for field, name in GIT_MAIN_OPT_CLI_NAMES.items()},
    **{alias: field for field, alias in GIT_MAIN_OPT_CLI_ALIASES.items()},
}
"""
The ``GitOpts`` field that each CLI name and alias of a main option stands for.
"""

_SWITCHED_OFF: Final[Mapping[str, str]] = {"paginate": "no_pager", "no_pager": "paginate"}
"""
The flag that each of ``-p`` and ``-P`` turns off, as they are one setting in git.
"""

_EXITING_OPTS: Final[frozenset[str]] = frozenset(
    {
        GIT_MAIN_OPT_CLI_NAMES["exec_path"],
        "--html-path",
        "--man-path",
        "--info-path",
        "--help",
        "-h",
        "--version",
        "-v",
    }
)
"""
The main options on which git prints something and exits (a bare ``--exec-path`` among them).
"""


def git_main_opt_split(
    main_opts: Sequence[str], index: int
) -> tuple[str, str | None, int]:
    """
    Split the main option at ``index`` into its name and value, as git reads it.

    Examples:

      * A flag has no value:

        >>> git_main_opt_split(["--bare"], 0)
        ('--bare', None, 1)

      * An option that takes a value takes the next argument, whatever it looks like:

        >>> git_main_opt_split(["-c", "-C"], 0)
        ('-c', '-C', 2)

      * The ``=`` form carries its value:

        >>> git_main_opt_split(["--git-dir=repo/.git"], 0)
        ('--git-dir', 'repo/.git', 1)

      * An argument that isn't an option ends git's main options:

        >>> git_main_opt_split(["status"], 0)
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read 'status' back into props: git takes it for the subcommand, not for a main option.

      * An option without its value is refused:

        >>> git_main_opt_split(["--namespace"], 0)
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read '--namespace' back into props: it takes a value, and none is given.

    :param main_opts: git's main options, as on the command line.
    :param index: the index of the option to split.
    :return: the option's name, its value or ``None`` for a flag, and the index of the next option.
    :raises GitUnreadablePropsException: when the argument isn't an option, or a value is missing.
    """
    arg = main_opts[index]
    if not arg.startswith("-"):
        raise GitUnreadablePropsException(arg, UNREADABLE_NOT_AN_OPTION)
    if arg in GIT_MAIN_OPTS_WITH_VALUE:
        if index + 1 >= len(main_opts):
            raise GitUnreadablePropsException(arg, UNREADABLE_MISSING_VALUE)
        return arg, main_opts[index + 1], index + 2
    name, equals, value = arg.partition("=")
    if equals and name in GIT_MAIN_OPTS_WITH_EQUALS_VALUE:
        return name, value, index + 1
    return arg, None, index + 1


def git_config_param_split(param: str) -> tuple[str, str | bool]:
    """
    Split a ``-c`` parameter into its key and value, at the first ``=``, as git does.

    Examples:

      * A key alone is true:

        >>> git_config_param_split("core.bare")
        ('core.bare', True)

      * An empty value stays empty:

        >>> git_config_param_split("user.name=")
        ('user.name', '')

      * Only the first ``=`` splits, so the value keeps the others:

        >>> git_config_param_split("alias.x=!a=b")
        ('alias.x', '!a=b')

    :param param: the value given to ``-c``.
    :return: the config key, and its value or ``True``.
    """
    key, equals, value = param.partition("=")
    return (key, value) if equals else (key, True)


def git_config_env_split(param: str) -> tuple[str, str]:
    """
    Split a ``--config-env`` parameter into its config key and env var name, at the last ``=``, as git does.

    Examples:

      * The env var name follows the last ``=``:

        >>> git_config_env_split("http.extraHeader=GIT_AUTH")
        ('http.extraHeader', 'GIT_AUTH')

        >>> git_config_env_split("a=b=ENV")
        ('a=b', 'ENV')

      * git refuses a parameter without ``=`` or without an env var name:

        >>> git_config_env_split("core.bare")
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read 'core.bare' back into props: git needs <name>=<envvar>, with an env var name.

        >>> git_config_env_split("core.bare=")
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read 'core.bare=' back into props: git needs <name>=<envvar>, with an env var name.

    :param param: the value given to ``--config-env``.
    :return: the config key and the env var name.
    :raises GitUnreadablePropsException: when there is no ``=`` or no env var name.
    """
    key, equals, env_name = param.rpartition("=")
    if not equals or not env_name:
        raise GitUnreadablePropsException(param, UNREADABLE_CONFIG_ENV)
    return key, env_name


def _set_config(
    opts: dict[str, Any], key: str, value: str | bool, field: str, other: str
) -> None:
    """
    Set a config key in ``field`` (``c`` or ``config_env``), and drop it from ``other``, as the later one wins in git.
    """
    opts.get(other, {}).pop(key, None)
    opts.setdefault(field, {})[key] = value


def _set_switch(opts: dict[str, Any], field: str, other: str) -> None:
    """
    Turn on the flag ``field``, and turn off ``other``, which is the same setting in git (``-p`` and ``-P``).
    """
    opts.pop(other, None)
    opts[field] = True


def _setter(field: str, make: Callable[[str], Any]) -> Callable[[dict[str, Any], str], None]:
    """
    Get the setter of a single-valued ``GitOpts`` field, which makes the field's value from the option's with ``make``.
    """

    def set_field(opts: dict[str, Any], value: str) -> None:
        opts[field] = make(value)

    return set_field


def _add_cap_c(opts: dict[str, Any], value: str) -> None:
    """
    Add a ``-C`` path after the earlier ones.
    """
    opts.setdefault("C", []).append(Path(value))


def _add_config(opts: dict[str, Any], value: str) -> None:
    """
    Add a ``-c`` parameter, which wins over an earlier one of the same key.
    """
    _set_config(opts, *git_config_param_split(value), "c", "config_env")


def _add_config_env(opts: dict[str, Any], value: str) -> None:
    """
    Add a ``--config-env`` parameter, which wins over an earlier one of the same key.
    """
    _set_config(opts, *git_config_env_split(value), "config_env", "c")


_VALUE_SETTERS: Final[Mapping[str, Callable[[dict[str, Any], str], None]]] = {
    "C": _add_cap_c,
    "c": _add_config,
    "config_env": _add_config_env,
    "exec_path": _setter("exec_path", Path),
    "git_dir": _setter("git_dir", Path),
    "work_tree": _setter("work_tree", Path),
    "namespace": _setter("namespace", str),
    "attr_source": _setter("attr_source", str),
    "list_cmds": _setter("list_cmds", lambda groups: groups.split(",")),
}
"""
How the value of each ``GitOpts`` field that takes one is read: its keys are ``GIT_MAIN_OPT_SEPARATE_VALUE_FIELDS``
and ``GIT_MAIN_OPT_EQUALS_VALUE_FIELDS`` together.
"""


def git_main_opt_apply(opts: dict[str, Any], name: str, value: str | None) -> None:
    """
    Apply one main option to ``opts``, as git applies it.

    Examples:

      * A flag is turned on:

        >>> _opts = {}
        >>> git_main_opt_apply(_opts, "--bare", None)
        >>> _opts
        {'bare': True}

      * Each ``-C`` is kept, in order:

        >>> git_main_opt_apply(_opts, "-C", "a")
        >>> git_main_opt_apply(_opts, "-C", "b")
        >>> [_p.as_posix() for _p in _opts["C"]]
        ['a', 'b']

      * ``-P`` turns off an earlier ``-p``, as they are one setting:

        >>> git_main_opt_apply(_opts, "-p", None)
        >>> git_main_opt_apply(_opts, "-P", None)
        >>> "paginate" in _opts, _opts["no_pager"]
        (False, True)

    :param opts: the options read so far, changed in place.
    :param name: the option's name.
    :param value: the option's value, or ``None`` for a flag.
    :raises GitUnreadablePropsException: when ``GitOpts`` has no field for the option, git doesn't know it, or git
        prints something and exits on it.
    """
    field = _FIELD_OF_NAME.get(name)
    if field is None:
        _apply_without_field(opts, name)
    elif field in _SWITCHED_OFF:
        _set_switch(opts, field, _SWITCHED_OFF[field])
    elif field in GIT_MAIN_OPT_FLAG_FIELDS:
        opts[field] = True
    elif value is not None:
        _VALUE_SETTERS[field](opts, value)
    else:
        _apply_without_field(opts, name)  # a bare --exec-path or --list-cmds doesn't set its field


def _apply_without_field(opts: dict[str, Any], name: str) -> None:
    """
    Apply a main option that sets no ``GitOpts`` field, as git applies it, or refuse it.

    :raises GitUnreadablePropsException: when ``GitOpts`` has no field for the option, git doesn't know it, or git
        prints something and exits on it.
    """
    if name == GIT_MAIN_OPT_NO_LITERAL_PATHSPECS:
        opts.pop("literal_pathspecs", None)
    elif name in _EXITING_OPTS:
        raise GitUnreadablePropsException(name, UNREADABLE_PRINTS_AND_EXITS)
    elif name == GIT_MAIN_OPT_SHALLOW_FILE:
        raise GitUnreadablePropsException(name, UNREADABLE_NO_FIELD)
    else:
        raise GitUnreadablePropsException(name, UNREADABLE_UNKNOWN_OPTION)


def parse_git_main_opts(main_opts: Sequence[str]) -> GitOpts:
    """
    Read git's main options back into ``GitOpts``, as git 2.53.0's ``handle_options()`` applies them.

    The result says what git applies, not what was asked:

    * a single-valued option keeps its last value, and ``-p``/``-P`` are one setting, the last one kept;
    * ``-c`` and ``--config-env`` add up key by key. git puts both in one ordered list, so a key set by both is kept
      only where it was set last. ``--config-env`` keeps the env var's name, not its value;
    * every ``-C`` is kept, in order, an empty one too;
    * ``--no-literal-pathspecs`` cancels ``--literal-pathspecs``;
    * nothing after the first ``--list-cmds=`` is read, as git lists the commands and exits there.

    A multi-valued config key given twice keeps only its last value.

    Examples:

      * No options give no ``GitOpts``:

        >>> parse_git_main_opts([])
        {}

      * A ``-C`` that is the value of ``-c`` isn't a directory:

        >>> _opts = parse_git_main_opts(["-c", "-C", "-C", "x"])
        >>> _opts["c"], [str(_p) for _p in _opts["C"]]
        ({'-C': True}, ['x'])

      * The last of ``-p`` and ``-P`` wins:

        >>> parse_git_main_opts(["-P", "--paginate"])
        {'paginate': True}

      * A key set by ``-c`` and then by ``--config-env`` is git's env var one:

        >>> parse_git_main_opts(["-c", "a.b=1", "--config-env", "a.b=ENV"])
        {'config_env': {'a.b': 'ENV'}}

      * Nothing after ``--list-cmds=`` applies:

        >>> parse_git_main_opts(["--bare", "--list-cmds=main,others", "--no-pager"])
        {'bare': True, 'list_cmds': ['main', 'others']}

      * An option ``GitOpts`` can't hold is refused:

        >>> parse_git_main_opts(["--shallow-file", "f"])
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read '--shallow-file' back into props: GitOpts has no field for it.

      * A bare ``--exec-path`` is refused, as git prints the path and exits:

        >>> parse_git_main_opts(["--exec-path"])
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read '--exec-path' back into props: git prints a value and exits on it, without running the subcommand.

      * An option git doesn't know is refused:

        >>> parse_git_main_opts(["--frobnicate"])
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read '--frobnicate' back into props: git has no such main option.

    :param main_opts: git's main options, as on the command line.
    :return: the options git applies.
    :raises GitUnreadablePropsException: when an argument isn't a main option, lacks its value, has no ``GitOpts``
        field, is unknown to git, or makes git print something and exit; or when git refuses a ``--config-env``.
    """
    opts: dict[str, Any] = {}
    index = 0
    while index < len(main_opts):
        name, value, index = git_main_opt_split(main_opts, index)
        git_main_opt_apply(opts, name, value)
        if "list_cmds" in opts:
            break  # git lists the commands and exits here
    for field in ("c", "config_env"):
        if opts.get(field) == {}:
            del opts[field]
    return cast(GitOpts, opts)


# endregion

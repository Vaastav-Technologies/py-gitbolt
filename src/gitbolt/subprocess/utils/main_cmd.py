#!/usr/bin/env python3
# coding=utf-8

"""
Utility functions related to processors specific to git commands using subprocess.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Final, cast

from vt.utils.commons.commons.core_py import is_unset, not_none_not_unset, Unset

from gitbolt.exceptions import GitUnreadablePropsException
from gitbolt.models import GitReadOpts
from gitbolt.subprocess.constants import (
    GIT_MAIN_OPT_BARE_FORM_FIELDS,
    GIT_MAIN_OPT_CLI_ALIASES,
    GIT_MAIN_OPT_CLI_NAMES,
    GIT_MAIN_OPT_EQUALS_VALUE_FIELDS,
    GIT_MAIN_OPT_FLAG_FIELDS,
    GIT_MAIN_OPT_SEPARATE_VALUE_FIELDS,
    GIT_MAIN_OPT_LIST_FIELDS,
    GIT_MAIN_OPT_DICT_FIELDS,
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
    GIT_MAIN_OPT_CLI_NAMES[field] for field in GIT_MAIN_OPT_SEPARATE_VALUE_FIELDS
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
        if opt == GIT_MAIN_OPT_CLI_NAMES.C and has_value:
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


# region reading main options back

UNREADABLE_NOT_AN_OPTION: Final[str] = (
    "git takes it for the subcommand, not for a main option"
)
UNREADABLE_UNKNOWN_OPTION: Final[str] = "git has no such main option"
UNREADABLE_MISSING_VALUE: Final[str] = "it takes a value, and none is given"
UNREADABLE_EQUALS_VALUE: Final[str] = "it takes its value after ="
UNREADABLE_CONFIG_ENV: Final[str] = "git needs <name>=<envvar>, with an env var name"
"""
The reasons given to ``GitUnreadablePropsException`` for main options that can't be read back.
"""

GIT_MAIN_OPTS_WITH_EQUALS_VALUE: frozenset[str] = frozenset(
    GIT_MAIN_OPT_CLI_NAMES[field] for field in GIT_MAIN_OPT_EQUALS_VALUE_FIELDS
)
"""
The main git options that take their value after ``=`` (``--git-dir=<path>``), as git 2.53.0's ``handle_options()``
reads them.
"""

_FIELD_OF_NAME: Final[Mapping[str, str]] = {
    **{
        name: field
        for field, name in GIT_MAIN_OPT_CLI_NAMES.items()
        if field not in GIT_MAIN_OPT_BARE_FORM_FIELDS.values()
    },
    **{alias: field for field, alias in GIT_MAIN_OPT_CLI_ALIASES.items()},
}
"""
The ``GitReadOpts`` field that each CLI name and alias of a main option stands for. A bare form, which shares its
option's name, isn't one: ``git_main_opt_read()`` reads it from ``GIT_MAIN_OPT_BARE_FORM_FIELDS``.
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


def _read_cap_c(value: str) -> list[Path]:
    """
    Read the value of a ``-C`` as the one path it adds.
    """
    return [Path(value)]


def _read_config(value: str) -> dict[str, str | bool | None | Unset]:
    """
    Read the value of a ``-c`` as the one key it sets.
    """
    key, config_value = git_config_param_split(value)
    return {key: config_value}


def _read_config_env(value: str) -> dict[str, str]:
    """
    Read the value of a ``--config-env`` as the one key it sets, with the env var's name.
    """
    key, env_name = git_config_env_split(value)
    return {key: env_name}


def _read_list_cmds(value: str) -> list[str]:
    """
    Read the value of a ``--list-cmds`` as its groups.
    """
    return value.split(",")


_VALUE_READERS: Final[Mapping[str, Callable[[str], Any]]] = {
    "C": _read_cap_c,
    "c": _read_config,
    "config_env": _read_config_env,
    "exec_path": Path,
    "git_dir": Path,
    "work_tree": Path,
    "shallow_file": Path,
    "namespace": str,
    "attr_source": str,
    "list_cmds": _read_list_cmds,
}
"""
How the value of each ``GitReadOpts`` field that takes one is read: its keys are ``GIT_MAIN_OPT_SEPARATE_VALUE_FIELDS``
and ``GIT_MAIN_OPT_EQUALS_VALUE_FIELDS`` together.
"""


def git_main_opt_read(name: str, value: str | None) -> GitReadOpts:
    """
    Read one main option, as given, into the ``GitReadOpts`` that it alone gives.

    Examples:

      * A flag is ``True``:

        >>> git_main_opt_read("-P", None)
        {'no_pager': True}

      * A ``-C`` gives its one path, and a ``-c`` its one key:

        >>> git_main_opt_read("-C", "a") == {"C": [Path("a")]}
        True

        >>> git_main_opt_read("-c", "a.b=1")
        {'c': {'a.b': '1'}}

      * A bare ``--exec-path``, which prints a path and exits, is ``get_exec_path``, while one with a path is
        ``exec_path``:

        >>> git_main_opt_read("--exec-path", None)
        {'get_exec_path': True}

        >>> git_main_opt_read("--exec-path", "core") == {"exec_path": Path("core")}
        True

      * An option git doesn't know is refused:

        >>> git_main_opt_read("--frobnicate", None)
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read '--frobnicate' back into props: git has no such main option.

      * An option that takes its value only after ``=`` is refused without it:

        >>> git_main_opt_read("--list-cmds", None)
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read '--list-cmds' back into props: it takes its value after =.

    :param name: the option's name.
    :param value: the option's value, or ``None`` when it is given without one.
    :return: the field the option stands for, with the value the option gives it.
    :raises GitUnreadablePropsException: when git doesn't know the option, or its value is missing or refused.
    """
    field = _FIELD_OF_NAME.get(name)
    if field is None:
        raise GitUnreadablePropsException(name, UNREADABLE_UNKNOWN_OPTION)
    if field in GIT_MAIN_OPT_FLAG_FIELDS:
        return cast(GitReadOpts, {field: True})
    if value is None:
        if field in GIT_MAIN_OPT_BARE_FORM_FIELDS:
            return cast(GitReadOpts, {GIT_MAIN_OPT_BARE_FORM_FIELDS[field]: True})
        raise GitUnreadablePropsException(name, UNREADABLE_EQUALS_VALUE)
    return cast(GitReadOpts, {field: _VALUE_READERS[field](value)})


def read_git_main_read_opts(main_opts: Sequence[str]) -> list[GitReadOpts]:
    """
    Read git's main options, as given and in their order, each into the ``GitReadOpts`` that it alone gives.

    Every option is read, also after one on which git would stop or exit. What git makes of them is left to git.

    Examples:

      * Each option is one entry, in the order given:

        >>> read_git_main_read_opts(["-p", "-P", "--bare"])
        [{'paginate': True}, {'no_pager': True}, {'bare': True}]

      * ``-c`` and ``--config-env`` stay apart:

        >>> read_git_main_read_opts(["-c", "a.b=1", "--config-env", "a.b=ENV"])
        [{'c': {'a.b': '1'}}, {'config_env': {'a.b': 'ENV'}}]

    :param main_opts: git's main options, as on the command line.
    :return: one ``GitReadOpts`` for each option, in order.
    :raises GitUnreadablePropsException: when an argument isn't a main option, git doesn't know it, or its value is
        missing or refused.
    """
    entries: list[GitReadOpts] = []
    index = 0
    while index < len(main_opts):
        name, value, index = git_main_opt_split(main_opts, index)
        entries.append(git_main_opt_read(name, value))
    return entries


def git_read_opts_combine(entries: Iterable[GitReadOpts]) -> GitReadOpts:
    """
    Combine ``GitReadOpts`` given one after the other into one, field by field.

    A field given again takes its later value, except that a list field (``C``) adds the later values after the
    earlier ones, and a dict field (``c``, ``config_env``) adds the later keys, a key given again keeping its later
    value. Different fields never change each other.

    Examples:

      * ``-C`` adds up, ``-c`` adds keys, and the rest takes the later value:

        >>> _opts = git_read_opts_combine(
        ...     [  # type: ignore[list-item] - plain dicts stand for the GitReadOpts entries
        ...         {"C": [Path("a")]}, {"namespace": "x"}, {"C": [Path("b")]}, {"namespace": "y"}
        ...     ]
        ... )
        >>> _opts == {"C": [Path("a"), Path("b")], "namespace": "y"}
        True

        >>> git_read_opts_combine(
        ...     [  # type: ignore[list-item] - plain dicts stand for the GitReadOpts entries
        ...         {"c": {"a.b": "1"}}, {"c": {"a.c": "2"}}, {"c": {"a.b": "5"}}
        ...     ]
        ... )
        {'c': {'a.b': '5', 'a.c': '2'}}

      * Nothing gives nothing:

        >>> git_read_opts_combine([])
        {}

    :param entries: the ``GitReadOpts`` to combine, in order. They aren't changed.
    :return: a new ``GitReadOpts`` with every field given.
    """
    combined: dict[str, Any] = {}
    for entry in entries:
        for field, value in cast(Mapping[str, Any], entry).items():
            if field in GIT_MAIN_OPT_LIST_FIELDS:
                combined[field] = [*combined.get(field, []), *value]
            elif field in GIT_MAIN_OPT_DICT_FIELDS:
                combined[field] = {**combined.get(field, {}), **value}
            else:
                combined[field] = value
    return cast(GitReadOpts, combined)


def parse_git_main_read_opts(main_opts: Sequence[str]) -> GitReadOpts:
    """
    Read git's main options into one ``GitReadOpts``, as given.

    Every option is read, in order, and what git makes of them is left to git:

    * an option given again takes its later value, but every ``-C`` is kept, in order, an empty one too;
    * ``-c`` and ``--config-env`` each add a key, a key given again keeping its later value. They are kept apart, as
      they are different options;
    * ``-p`` and ``-P``, ``--literal-pathspecs`` and ``--no-literal-pathspecs`` are kept as given, also both;
    * options after ``--list-cmds=``, ``--help`` or ``--version`` are read too.

    ``read_git_main_read_opts()`` gives the options one by one, in their order.

    Examples:

      * No options give no ``GitReadOpts``:

        >>> parse_git_main_read_opts([])
        {}

      * A ``-C`` that is the value of another option isn't a directory:

        >>> _opts = parse_git_main_read_opts(["--namespace", "-C", "-C", "x"])
        >>> _opts["namespace"], [str(_p) for _p in _opts["C"]]
        ('-C', ['x'])

      * ``-p`` and ``-P`` are both kept, as given:

        >>> parse_git_main_read_opts(["-P", "--paginate"])
        {'no_pager': True, 'paginate': True}

      * ``-c`` and ``--config-env`` are kept apart:

        >>> parse_git_main_read_opts(["-c", "a.b=1", "--config-env", "a.b=ENV"])
        {'c': {'a.b': '1'}, 'config_env': {'a.b': 'ENV'}}

      * Options after ``--list-cmds=`` are read too:

        >>> parse_git_main_read_opts(["--bare", "--list-cmds=main,others", "--no-pager"])
        {'bare': True, 'list_cmds': ['main', 'others'], 'no_pager': True}

      * An option git doesn't know is refused:

        >>> parse_git_main_read_opts(["--frobnicate"])
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read '--frobnicate' back into props: git has no such main option.

    :param main_opts: git's main options, as on the command line.
    :return: the options given.
    :raises GitUnreadablePropsException: when an argument isn't a main option, git doesn't know it, or its value is
        missing or refused.
    """
    return git_read_opts_combine(read_git_main_read_opts(main_opts))


# endregion

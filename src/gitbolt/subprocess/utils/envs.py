#!/usr/bin/env python3
# coding=utf-8

"""
Read the env vars that git gets back into ``GitEnvVars``.

The subprocess backend gives git its env vars as text. Reading them back converts each value to the type its
``GitEnvVars`` field declares, so that a ``Path`` field gives a ``Path`` and a flag gives a ``bool`` or its number.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import UnionType
from typing import (
    Any,
    Final,
    Literal,
    Union,
    cast,
    get_args,
    get_origin,
    get_type_hints,
)

from gitbolt.exceptions import GitUnreadablePropsException
from gitbolt.models import GitEnvVars
from gitbolt.subprocess.constants import PROXY_ENV_VARS

UNREADABLE_ENV_VALUE: Final[str] = (
    "the value doesn't fit the type that GitEnvVars declares for it"
)
"""
The reason ``parse_git_envs()`` gives to ``GitUnreadablePropsException`` for a value it can't convert.
"""

GIT_TRUE_WORDS: Final[frozenset[str]] = frozenset({"true", "yes", "on"})
GIT_FALSE_WORDS: Final[frozenset[str]] = frozenset({"false", "no", "off", ""})
"""
The words git reads as a boolean, in any case (``git_parse_maybe_bool_text()`` in git 2.53.0's ``parse.c``).
"""


# TODO: move EnvVarKind, env_var_kind() and _flatten() to vt-commons, as other projects can read type annotations the
#  same way.
@dataclass(frozen=True)
class EnvVarKind:
    """
    The kinds of value that a ``GitEnvVars`` field accepts.
    """

    text: bool
    """Any text, kept as it is."""
    path: bool
    """A ``Path``."""
    flag: bool
    """A ``bool``."""
    numbers: frozenset[int]
    """The numbers of its ``Literal``s."""


def env_var_kind(annotation: Any) -> EnvVarKind:
    """
    Get the kinds of value that a type annotation of ``GitEnvVars`` accepts.

    Examples:

      * Text, or a path:

        >>> env_var_kind(str | int)
        EnvVarKind(text=True, path=False, flag=False, numbers=frozenset())

        >>> env_var_kind(Path)
        EnvVarKind(text=False, path=True, flag=False, numbers=frozenset())

      * A flag with its numbers:

        >>> env_var_kind(Literal[0, 1] | bool)
        EnvVarKind(text=False, path=False, flag=True, numbers=frozenset({0, 1}))

    :param annotation: the annotation of a ``GitEnvVars`` field.
    :return: what the field accepts.
    """
    members = _flatten(annotation)
    numbers = frozenset(
        member
        for member in members
        if isinstance(member, int) and not isinstance(member, bool)
    )
    return EnvVarKind(
        text=str in members, path=Path in members, flag=bool in members, numbers=numbers
    )


def _flatten(annotation: Any) -> set[Any]:
    """
    Get the members of a union, and the values of its ``Literal``s.

    Examples:

      * A union gives its members, written either way:

        >>> _flatten(str | Path) == {str, Path}
        True

        >>> _flatten(Union[int, None]) == {int, type(None)}
        True

      * A ``Literal`` gives its values, also inside a union:

        >>> _flatten(Literal[0, 1] | bool) == {0, 1, bool}
        True

      * Any other annotation is its only member:

        >>> _flatten(Path) == {Path}
        True
    """
    origin = get_origin(annotation)
    if origin in (Union, UnionType):
        return {member for arg in get_args(annotation) for member in _flatten(arg)}
    if origin is Literal:
        return set(get_args(annotation))
    return {annotation}


@cache
def git_env_var_kinds() -> Mapping[str, EnvVarKind]:
    """
    Get what each ``GitEnvVars`` field accepts, by its name.

    It is worked out once, as ``GitEnvVars`` doesn't change.

    Examples:

      * A path, text, or a flag that also takes numbers and a path:

        >>> git_env_var_kinds()["GIT_DIR"]
        EnvVarKind(text=False, path=True, flag=False, numbers=frozenset())

        >>> git_env_var_kinds()["GIT_AUTHOR_NAME"]
        EnvVarKind(text=True, path=False, flag=False, numbers=frozenset())

        >>> git_env_var_kinds()["GIT_TRACE"]
        EnvVarKind(text=False, path=True, flag=True, numbers=frozenset({0, 1, 2, 3, 4, 5, 6, 7, 8, 9}))

      * Only the fields of ``GitEnvVars`` are keys, by their names:

        >>> "GIT_FROBNICATE" in git_env_var_kinds()
        False

    :return: the kinds of value of each field.
    """
    return {
        name: env_var_kind(hint) for name, hint in get_type_hints(GitEnvVars).items()
    }


def git_env_var_name(name: str) -> str | None:
    """
    Get the ``GitEnvVars`` field of an env var that git gets, or ``None`` if ``GitEnvVars`` has none.

    gitbolt gives git the proxy env vars in lower case, so those are read in either case.

    Examples:

      * A git env var is its field:

        >>> git_env_var_name("GIT_DIR")
        'GIT_DIR'

      * A proxy env var is read in either case:

        >>> git_env_var_name("https_proxy"), git_env_var_name("HTTPS_PROXY")
        ('HTTPS_PROXY', 'HTTPS_PROXY')

      * Other env vars have no field:

        >>> git_env_var_name("PATH") is None
        True

    :param name: the env var's name, as git gets it.
    :return: the name of its ``GitEnvVars`` field, or ``None``.
    """
    from_lower = {lower: upper for upper, lower in PROXY_ENV_VARS.items()}
    field = from_lower.get(name, name)
    return field if field in git_env_var_kinds() else None


def git_env_value_convert(name: str, text: str, kind: EnvVarKind) -> Any:
    """
    Convert an env var's text to the type its ``GitEnvVars`` field declares.

    Text is kept when the field accepts it. Otherwise a number of the field's ``Literal``s gives that number, a number
    or a git boolean word gives a ``bool`` when the field is a flag, and anything else gives a ``Path`` when the field
    accepts one.

    Examples:

      * A field that accepts text keeps it:

        >>> git_env_value_convert("GIT_AUTHOR_DATE", "1700000000", env_var_kind(str | int))
        '1700000000'

      * A number of the field's ``Literal``s gives that number; another one gives a ``bool``:

        >>> git_env_value_convert("GIT_TRACE", "2", env_var_kind(Literal[1, 2] | bool | Path))
        2

        >>> git_env_value_convert("GIT_NO_REPLACE_OBJECTS", "0", env_var_kind(Literal[1] | bool))
        False

      * git's boolean words give a ``bool``, in any case:

        >>> git_env_value_convert("GIT_NO_REPLACE_OBJECTS", "True", env_var_kind(Literal[1] | bool))
        True

      * Other text gives a ``Path`` where the field accepts one:

        >>> git_env_value_convert("GIT_TRACE", "trace.log", env_var_kind(Literal[1] | bool | Path)).as_posix()
        'trace.log'

      * Text that fits none of the field's types is refused:

        >>> git_env_value_convert("GIT_ADVICE", "maybe", env_var_kind(Literal[0] | bool))
        Traceback (most recent call last):
        gitbolt.exceptions.GitUnreadablePropsException: Can't read 'GIT_ADVICE=maybe' back into props: the value doesn't fit the type that GitEnvVars declares for it.

    :param name: the name of the ``GitEnvVars`` field.
    :param text: the env var's value, as git gets it.
    :param kind: what the field accepts.
    :return: the value, in a type the field declares.
    :raises GitUnreadablePropsException: when the text fits none of the field's types.
    """
    if kind.text:
        return text
    if text.isdigit() and int(text) in kind.numbers:
        return int(text)
    if kind.flag and text.isdigit():
        return int(text) != 0
    if kind.flag and text.lower() in GIT_TRUE_WORDS | GIT_FALSE_WORDS:
        return text.lower() in GIT_TRUE_WORDS
    if kind.path:
        return Path(text)
    raise GitUnreadablePropsException(f"{name}={text}", UNREADABLE_ENV_VALUE)


def parse_git_envs(envs: Mapping[str, str]) -> GitEnvVars:
    """
    Read the env vars that git gets back into ``GitEnvVars``.

    Only env vars that ``GitEnvVars`` names are kept. Each value is converted to the type its field declares (see
    ``git_env_value_convert()``).

    Examples:

      * No env vars give no ``GitEnvVars``:

        >>> parse_git_envs({})
        {}

      * Each value gets its field's type, and other env vars are left out:

        >>> _envs = parse_git_envs({"GIT_DIR": "repo/.git", "GIT_TRACE": "1", "PATH": "/bin", "http_proxy": "p:1"})
        >>> _envs["GIT_DIR"].as_posix(), _envs["GIT_TRACE"], _envs["HTTP_PROXY"], "PATH" in _envs
        ('repo/.git', 1, 'p:1', False)

    :param envs: the env vars that git gets.
    :return: those of them that ``GitEnvVars`` names, with typed values.
    :raises GitUnreadablePropsException: when a value fits none of its field's types.
    """
    kinds = git_env_var_kinds()
    parsed: dict[str, Any] = {}
    for name, text in envs.items():
        field = git_env_var_name(name)
        if field is not None:
            parsed[field] = git_env_value_convert(field, text, kinds[field])
    return cast(GitEnvVars, parsed)

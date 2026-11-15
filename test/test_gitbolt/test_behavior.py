#!/usr/bin/env python3
# coding=utf-8

"""
Tests for reading ``GB_EXACT_GIT_UNSAFE_BEHAVE`` when gitbolt is imported.

Each test imports gitbolt in a new Python process, as the variable is read only once, at import.
"""
import os
import subprocess
import sys

import pytest


def import_gitbolt(value: str | None) -> subprocess.CompletedProcess[str]:
    """
    Import gitbolt in a new Python process with ``GB_EXACT_GIT_UNSAFE_BEHAVE`` set to ``value`` (unset for ``None``),
    and print ``EXACT_GIT_BEHAVIOR``.
    """
    env = {key: val for key, val in os.environ.items() if key != "GB_EXACT_GIT_UNSAFE_BEHAVE"}
    if value is not None:
        env["GB_EXACT_GIT_UNSAFE_BEHAVE"] = value
    return subprocess.run([sys.executable, "-c", "import gitbolt; print(gitbolt.EXACT_GIT_BEHAVIOR)"], env=env,
                          capture_output=True, text=True)


@pytest.mark.parametrize(("value", "expected"), [(None, "False"), ("1", "True"), ("off", "False")])
def test_read_at_import(value: str | None, expected: str):
    result = import_gitbolt(value)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == expected


def test_invalid_value_fails_the_import():
    result = import_gitbolt("maybe")
    assert result.returncode != 0
    assert "gitbolt.exceptions.GitboltError: ValueError: Invalid GB_EXACT_GIT_UNSAFE_BEHAVE value: 'maybe'" in result.stderr

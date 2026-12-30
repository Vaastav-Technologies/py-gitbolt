import pickle
from subprocess import CalledProcessError

from gitbolt.subprocess.exceptions import GitCmdException


def test_git_cmd_exception_pickle_round_trip():
    cause = CalledProcessError(128, ["git", "ls-tree", "no-such-ref"], stderr=b"fatal")
    exc = GitCmdException(
        "Git failed", called_process_error=cause, exit_code=42, context="test"
    )

    restored = pickle.loads(pickle.dumps(exc))

    assert type(restored) is GitCmdException
    assert str(restored) == str(exc)
    assert restored.exit_code == 42
    assert restored.kwargs == exc.kwargs
    assert restored.called_process_error.returncode == 128
    assert restored.called_process_error.cmd == cause.cmd
    assert restored.called_process_error.stderr == b"fatal"

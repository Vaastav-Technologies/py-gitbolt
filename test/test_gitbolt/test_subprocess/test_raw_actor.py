from datetime import timedelta

import pytest

from gitbolt.subprocess.utils.models import GitRawActor


@pytest.mark.parametrize(("offset", "minutes"), [(b"+0530", 330), (b"-0330", -210)])
def test_commit_offset_preserves_instant(offset: bytes, minutes: int) -> None:
    actor = GitRawActor.from_commit_bytes(b"A <a@example.org> 1780211249 " + offset)

    assert actor.time.timestamp() == 1780211249
    assert actor.time.utcoffset() == timedelta(minutes=minutes)

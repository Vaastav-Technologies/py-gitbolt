from pathlib import Path


def test_repository_paths(repo_root, repo_remote, repo_local):
    assert isinstance(repo_root, Path)
    assert isinstance(repo_remote, Path)
    assert isinstance(repo_local, Path)
    assert repo_remote.parent == repo_local.parent == repo_root

    target = repo_local / "a"
    target.write_text("x")
    assert target.read_text() == "x"

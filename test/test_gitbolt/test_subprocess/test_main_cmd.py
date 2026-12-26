from gitbolt.subprocess.utils.main_cmd import git_main_opts_clean_cap_c


def test_directory_named_cap_c_is_consumed_as_a_value() -> None:
    options = ["--no-pager", "-C", "-C", "-C", "subdir", "--bare"]

    assert git_main_opts_clean_cap_c(options) == ["--no-pager", "--bare"]
    assert options == ["--no-pager", "-C", "-C", "-C", "subdir", "--bare"]

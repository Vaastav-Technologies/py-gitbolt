# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Date format: YYYY-MM-DD

## [0.0.1] - 2026-12-29

### Added

- `Git.props` tells what a `Git` will run with, without running git:
  - What it was given: `opts`, its main options as given, overrides included; `opts_in_order()`, each of them in the
    order git reads them; and `envs`, the env vars it gives git. Options and env vars given as text, as from the
    command line, are read too. A bare `--exec-path` is read as `get_exec_path`.
  - The settings git ends up with, as git 2.53.0 works them out from those options and env vars:
    - repository: `effective_dir` (the directory its commands run in, after every `-C`), `git_dir`, `work_tree`,
      `bare`, `namespace` and `shallow_file`;
    - pager: `paginate` and `pager`;
    - pathspecs: `literal_pathspecs`, `glob_pathspecs`, `noglob_pathspecs` and `icase_pathspecs`;
    - behaviour: `replace_objects`, `lazy_fetch`, `optional_locks`, `advice`, `exec_path` and `attr_source`.

    Each but `effective_dir` is `None` when the `Git` leaves it to git.
- `GitProps`, `GitOpts`, `GitReadOpts` and `GitEnvVars` can be imported from `gitbolt`.
- `GitEnvVars` takes `GIT_NAMESPACE`, `GIT_SHALLOW_FILE`, `GIT_LITERAL_PATHSPECS`, `GIT_GLOB_PATHSPECS`,
  `GIT_NOGLOB_PATHSPECS`, `GIT_ICASE_PATHSPECS`, `GIT_NO_LAZY_FETCH`, `GIT_OPTIONAL_LOCKS`, `GIT_EXEC_PATH` and
  `GIT_ATTR_SOURCE`.
- `GitUnreadablePropsException` is raised on reading `props` when a setting can't be read back, like a main option
  that git doesn't have, or an env var of the wrong type. Commands still run.
- Lenient mode: with `GB_LENIENT=1`, gitbolt reads commits with broken dates, with a `GitLenientWarning`, instead of
  refusing them. `cat_file_commit_data()` also takes `lenient`, to choose per call.

### Changed

- Every command starts in the directory of its `Git`, as `git -C` does. `version()`, `exec_path()`, `html_path()`,
  `info_path()`, `man_path()` and `hash_object_subcmd()` started in the current directory instead.
- `git_root_dir` and `prefer_cli` of a `Git` are read-only. Assigning either raises `AttributeError`. Pass them to
  `get_git()` or `get_git_command()` instead.
- A commit date that isn't well formed is refused with `GitExitingException`, unless lenient mode is on.

### Fixed

- Commit times read with `cat_file_commit_data()` keep the commit's own offset. They were moved by the difference
  between the machine's time zone and the commit's.
- Main options given as text, combined with a `C` override, no longer raise `IndexError` or lose the wrong
  arguments when another option's value is `-C` (like `--namespace -C`), or when the text ends with `-C`.
- Unlocking a worktree runs `git worktree unlock` instead of `git worktree lock`.

## [0.0.1.dev3] - 2026-12-25

### Added

- `HashObject`, `WritingHashObject`, `Worktree` and `CanOverrideGitEnvs` can be imported from `gitbolt`, and strict
  type checkers recognise the type that `get_git_command()` returns.
- The docs say which directory `hash_object_subcmd()` and `writing_hash_object_subcmd()` work in.

### Changed

- The pytest fixtures `repo_root`, `repo_remote` and `repo_local` now return `pathlib.Path` objects.
- The `env` of `run()` and `popen()` is git's whole environment, as in `subprocess.run()`. Pass
  `env={**os.environ, ...}` to add to the current one. `env` wins over the env vars set on the `Git`.

### Removed

- `GIT_HTTP_PROXY` and `GIT_HTTPS_PROXY`, which had no effect, as git doesn't read them. Use `HTTP_PROXY`,
  `HTTPS_PROXY`, `ALL_PROXY` and `NO_PROXY` instead. gitbolt passes them to git in lower case.

### Fixed

- An `exec_path` override no longer makes every command print git's exec path and do nothing.
- `get_git_command(envs=...)` passes the env vars to git also when no `opts` are given.
- `run(env=...)` and `popen(env=...)` no longer ignore `env` when no env vars are set on the `Git`.
- `exec_path()`, `html_path()`, `info_path()` and `man_path()` use the env vars given to the `Git`.
- `get_git()` and `get_git_command()` without a directory use the current one, not the one in which gitbolt was
  imported.
- A main git option set to `False` (like `no_pager=False`) is left out, and undoes an earlier `True`.
- `git_opts_override(list_cmds=...)` works. It always failed with "unknown option".
- `GIT_TRACE_CURL`, `GIT_TRACE_SHALLOW`, `GIT_TRACE_PACK_ACCESS` and `GIT_REDACT_COOKIES` pass type checking, and are
  kept by later overrides.
- Changing a list or a dict after passing it to gitbolt no longer changes the `Git` made with it.
- Non-ASCII paths work on Windows systems whose code page isn't UTF-8. Paths that aren't valid UTF-8 are read too.
- `ls_tree()` keeps the spaces at the start of the first path and at the end of the last one.
- A custom validator or CLI args builder given to `LsTreeCommandImpl` is used.
- `hash_object(stdin_paths=[])` returns an empty list instead of failing.
- `writing_hash_object_subcmd().multi_hash_objects()` accepts a relative `tmpdir`.
- Worktree repair now runs `git worktree repair` instead of `git worktree remove`.
- Worktree prune now runs `git worktree prune`, and leaves the expiry to git by default. `expire=False` passes
  `--no-expire`.

## [0.0.1.dev2] - 2026-11-24

### Fixed

- The documented examples of `GitCmdException` are right on Python 3.15 too.

## [0.0.1.dev1] - 2026-11-24

### Fixed

- Making an empty tree with `mktree_tree_make()` or `mktree_tree_data_make()` no longer gives the trees made after it
  in the same session the wrong hash.
- Trees of sha256 repositories are read correctly with `cat_file_tree_data()` and `cat_file_tree_content()`. They were
  misread, and reading could go on forever. `parse_cat_file_tree()` takes an `id_size` for them.
- Malformed trees are refused with an error. Reading one could go on forever.

## [0.0.0] - 2026-10-07

First non-dev release of gitbolt.

### Added

- `git hash-object` on the existing command stack (`#14`): `HashObject` /
  `WritingHashObject`.
- stdin-only overloads that return a single hash.
- `multi_hash_objects` (a GitBolt utility that writes each stdin to a temp file
  and hashes them in one process).
- Hashing works outside a repository; `-w` requires a repository.

## [0.0.0.dev27] - 2026-09-24

### Added

- Listed Thamotharan R as a project author.

### Fixed

- `GitSession` ignores a broken pipe when closing a git process that already exited (`#11`).
  This avoids `BrokenPipeError` on macOS in `test_one_wrong_command_does_not_affect_others`.

## [0.0.0.dev26] - 2026-09-22

### Added

- Introduced initial Changelog.
- Preserved caller order of main git command options and env vars when forming commands (`#2`).
  `build_main_cmd_args()` and `str(git)` now follow the order passed to `git_opts_override()` / `git_envs_override()`.

### Changed

- `merge_typed_dicts` keeps insertion order: existing fallback keys first, then new keys from each override.
- `GitCommand.build_main_cmd_args()` walks `_main_cmd_opts` instead of a fixed `-C`, `-c`, `--exec-path` sequence.

## [0.0.0.dev25] - 2026-08-06

### Added

- String representation of git commands to ease debugging.
- Worktree lifecycle functions.
- Warnings for unstable worktree implementations.

### Changed

- Subcommand properties are now functions (clearer intent; created lazily).
- `clone` and `subcmd` methods separated so cloning no longer raised the worktree warning.

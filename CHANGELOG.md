# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Date format: YYYY-MM-DD

## [Unreleased]

### Changed

- The pytest fixtures `repo_root`, `repo_remote` and `repo_local` now return
  `pathlib.Path` objects. Replace `path.write("text")` with `path.write_text("text")`
  and `path.join("file")` with `path / "file"`.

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

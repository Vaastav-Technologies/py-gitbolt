# gitbolt

Typed Python interfaces for git commands. The default implementation runs the `git` CLI as a subprocess. Once every
subcommand and function is implemented, a pygit2 implementation follows behind the same interfaces (see Backends).

## Layout

- `src/gitbolt/base.py`, `add.py`, `ls_tree.py`, `hash_object.py`, `models.py`: the interfaces (`Protocol`s) and
  models. They never name the subprocess backend.
- `src/gitbolt/subprocess/`: the subprocess implementation (`base.py`, `impl/`, `runner/`, `utils/`).
- `src/gitbolt/__init__.py`: the public API and the composition root, `get_git()`.
- `src/gitbolt/pytest_plugin.py`: the repository fixtures, registered as a `pytest11` entry point.
- `docs/git/*.md`: user docs whose examples run as doctests.
- `test/test_gitbolt/`: the pytest suite, mirroring `src/gitbolt/`.

## Commands

Run from the repo root, with the `.venv` active:

- `pytest`: the suite plus every module doctest and every `*.md` doctest (see `addopts` in `pyproject.toml`).
  Add `-n auto` (pytest-xdist) for speed.
- `ruff check .` and `ruff format .`
- `mypy -p gitbolt`

CI runs these on Linux, Windows and macOS, with Python 3.12, 3.13 and the latest 3.x. Code, tests and doctests must
pass on all three systems: no POSIX-only paths, shells or line endings.

### In a worktree

Worktrees live in `.claude/worktrees/`. The main `.venv` has gitbolt installed in editable mode from the main checkout,
so a worktree run silently tests the main checkout's code. From a worktree run
`PYTHONPATH=src ../../../.venv/Scripts/python.exe -m pytest`, and `MYPYPATH=src` for mypy. Check `gitbolt.__file__`
when in doubt.

## Git commands

- **Each git command is reached as `git.<cmd_name>_subcmd().<cmd_name>(...)`**: `Git` has a `<cmd_name>_subcmd()` method
  that returns the command's interface, and the interface has a `<cmd_name>()` method that runs it. For example,
  `git.add_subcmd().add(...)` and `git.hash_object_subcmd().hash_object(...)`. A dash in a git name becomes `_`.
  Nested subcommands repeat the pattern, as in `git.worktree_subcmd().add_subcmd().add(...)`.
- **Signatures match git's behaviour exactly, at type-check time**, so that mypy catches a wrong call before it runs.
  Option names, types, required and mutually exclusive arguments, and return types follow git's documentation.
  Use `Literal`s, keyword-only parameters and `TypedDict` options (`Unpack[...]`) to make invalid calls fail type
  checking.
- **Use `@overload`s to cover each call form**: one overload for each valid combination of arguments, each with its
  own return type where git's output differs. `Add.add()` has an overload for pathspecs, one for
  `pathspec_from_file` and one for reading pathspecs from stdin. `Version.version()` returns a different type when
  `build_options=True`.
- **Implement an interface only when absolutely necessary**, not because the other commands do. A command is a
  `RootDirOp` only if it can't do its job without a root directory:
  - `Version` isn't one, as git's version doesn't depend on a directory.
  - `HashObject` isn't one, as it only hashes, which needs no repository. `WritingHashObject` is one, as it writes into
    a repository.
  - Every command still starts in the directory of the `Git`, as git does with `-C`, whether or not it is a `RootDirOp`
    (#37, #144).
- **Check validity against git's source code**, not only its documentation. For now, git 2.53.0
  (<https://github.com/git/git/tree/v2.53.0>). A command's options and their checks are mostly in
  `builtin/<cmd-name>.c`. Base each signature and overload on what that version accepts and refuses.
- **Broken data is refused by default (strict), and read with a warning in lenient mode** (`GB_LENIENT`, or
  `lenient=True` per call). Strict mode may refuse data that git still reads, but only data that is malformed or that
  Python can't hold. All other data is read in both modes. Use this switch (`gitbolt.behavior`) wherever refusing would
  block work on old repositories. The warning names the object and says how it was read.
- **New commands return typed models** with named fields, not git's raw text output, so that every backend can
  produce them. Existing commands that return `str` keep doing so for now.

## Backends

- **The interfaces must not rule out pygit2.** Nothing in the interface modules assumes a process, argv, stdout or
  `Popen`. Check each new interface for whether pygit2 could implement it.
- **Behaviour follows git, not the backend.** A pygit2 implementation accepts, refuses and returns exactly what git
  2.53.0 does. Where libgit2 differs, the implementation makes up the difference.
- **pygit2 fills its gaps in this order** (a lasting design choice, not a stopgap):
  1. Build the operation from methods of the same interfaces, supplying any plumbing that is missing (e.g.
     `worktree repair --relative-paths`). Automated tests check that the result matches git's.
  2. Otherwise delegate to the subprocess implementation. This includes what only the CLI has, like `exec_path()`,
     `html_path()`, `man_path()`, `info_path()` and git's version, which stay on `Git` for now.
- **pygit2 comes last**: no pygit2 code until the subprocess implementation covers every subcommand and function.

## Code

- **Models have named fields** (e.g. `encoding`, `signature` on a commit), not generic `dict`s or lists of tuples, even
  when those keep more. A list of small named dataclasses holds only what cannot be named.
- **Keep functions short**, one job each: split parsing, checking and building into separate functions, each with its
  own doctests.
- **A suppression covers one object and says why**: put the name on its own line and write the reason after the code,
  e.g. `UNSET,  # noqa: F401 - the module doctests use it`. The same goes for `# type: ignore[...]`.
- **Names come from one source**, never repeated as literals: CLI names from `GIT_MAIN_OPT_CLI_NAMES`, the keys of
  `GitReadOpts` and `GitEnvVars` from `GIT_READ_OPT_NAMES` and `GIT_ENV_VAR_NAMES`. A test ties each name holder to
  what it names, so a new key can't be left out. The interface modules never import the backend's constants.
- **Read back what was given.** A method that reports settings (like `Git.props`) gives the options and env vars as
  they were given, in order, without consolidating or interpreting them, and doesn't stop early unless the input
  can't be read. Each setting derived from them is its own property, `None` when they don't decide it.
- **An override keeps the type-check guarantees**: it must never type-check when it would make git do something other
  than run the command. A form that only reports (a bare `--exec-path`) is a read-only flag (`get_exec_path`), never a
  value an override can set.

## Tests

- **Run git through gitbolt**, never through `subprocess`, in every test and in every fixture or helper of the tests:
  - gitbolt's interfaces for every command it provides.
  - `git.subcmd_unchecked().run([...])` for a subcommand gitbolt does not provide yet, such as `init`.
  - `git.session(...)` for long-running processes, such as `cat-file --batch` or `mktree --batch`.
- **Use gitbolt's own fixtures** for repositories (no import needed):
  - `repo_root`: an empty directory, which is not a repository yet.
  - `repo_remote`: a bare repository.
  - `repo_local`: a clone of `repo_remote`.
- **An option that the fixtures lack** (like `git init --object-format`) is no reason to leave gitbolt: start from
  `repo_root` and run the subcommand through gitbolt.
- **Before writing a test file**, read the tests next to it and `src/gitbolt/pytest_plugin.py`, and follow them.
- **Test every backend, as extensively as possible.** Once a second backend exists, the same tests run against each
  backend through a backend-parametrized fixture. Each behaviour a backend builds or delegates (see Backends) is
  checked against git's own result.
- **Check derived settings against git itself** where git can report them (`rev-parse`, `git var`, how a command
  behaves), not only against hand-written expectations.
- **Never depend on which git `PATH` finds.** Env overrides replace the whole environment (#6), so a `Git` with envs
  may run another git than one without (#193). Check the output, not that it equals another `Git`'s.

## Git and releases

- `develop` is the integration branch; `main` is the default branch on GitHub.
- **Never push**, branches or tags. Pushing a `v*.*.*` tag publishes to PyPI without waiting for the tests.
- **Merge with `--no-ff`**, always.
- **Small stacked PRs.** A feature is split into small PRs with a stated review order, one branch each
  (`feat/<topic>-<piece>`), stacked on the feature branch and linked in a GitHub stack. The feature branch reaches
  `develop` by one final PR. Before a merged stacked branch is deleted, the PR on it is retargeted, as GitHub closes
  a PR whose base is deleted.
- **Review fixes don't rebase.** Once a PR is under review, a fix is a new commit on its branch, never a rebase or a
  force-push. It reaches the branches above by a signed merge of the parent into the child ("Take in the review fixes
  of #N"), which also holds the child's adaptations, and says so.
- **`CHANGELOG.md` and the version change only on `develop`**, after the merges, never on a PR branch, where they
  would conflict with other merges.
- **Closing keywords act only on merges into `main`.** After a merge into `develop`, close the issues it resolves by
  hand.
- **Commits are atomic**: one logical change that passes the tests on its own. Technical detail goes in the commit,
  merge and tag messages.
- **`CHANGELOG.md` is for users**: say what they get, not which functions changed. Anything users switch or configure
  (like an env var) is documented in `README.md`.
- **A release** is made on `develop`, after the merges, as the last commits:
  1. "Fill in the CHANGELOG up to X": the changelog only, with the version heading and date.
  2. "Release \`X\`": only the version in `pyproject.toml` and `uv.lock`. A summary line and bullets, then the
     trailers. Signed, with `--signoff`.
  3. A signed tag on it with exactly its message: `git tag -s -u <key> vX -m "$(git log -1 --format=%B)"`. The tag name
     has no dot before `dev` (`v0.0.1dev2` for `0.0.1.dev2`).

  Any other change goes in its own commit before these, so the release commit stays last.

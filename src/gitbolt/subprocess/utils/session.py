#!/usr/bin/env python3
# coding=utf-8

"""
Git command sessions utilities for long-running commands.

Create sessions for long-running commands and communicate with them using their stdin/stdout.

Much faster that subprocess creation for each input/output pair.
"""
import errno
import re
import subprocess
from typing import Iterable, Iterator, IO, cast

from vt.utils.errors.error_specs import ERR_INVALID_USAGE, ERR_DATA_FORMAT_ERR

from gitbolt.behavior import LENIENT
from gitbolt.exceptions import GitExitingException
from gitbolt.subprocess.utils.models import GitRawActor, GitRawSignature, GPGGitRawSignature, SSHGitRawSignature, \
    RawCommitBytesObj, RawBytesValsOfCommit


def _close_session_popen(popen: subprocess.Popen[bytes], exc_type, exc_value, traceback) -> None:
    """
    Close a session ``Popen`` and ignore a broken pipe.

    A git process started with a bad command can exit before the session does. Closing its stdin
    then raises ``BrokenPipeError`` (common on macOS) or a matching ``OSError``.
    """
    try:
        popen.__exit__(exc_type, exc_value, traceback)
    except BrokenPipeError:
        return
    except OSError as err:
        if err.errno in {errno.EPIPE, errno.ECONNRESET}:
            return
        if getattr(err, "winerror", None) in {109, 232}:
            return
        raise


# region blob
def cat_file_blob_content(
    cat_file_popen: subprocess.Popen[bytes], blob_hash: bytes, require_type: bytes | None = None
) -> bytes:
    """
    Read git blob contents using a long-running batched cat-file process.

    Spawning new ``git show`` processes can be slower and resource consuming.

    Note: ``cat_file_popen`` must pipe its ``stdin`` and ``stdout`` and run in ``bytes`` mode.

    :param cat_file_popen: long-running ``git cat-file --batch`` process in bytes mode and pipes its stdin and stdout.
    :param blob_hash: hash to be read from cat-file.
    :param require_type: Optional git object type for validation.
    :return: contents of blob hash in bytes.
    :raises GitExitingException: when the lookup fails or the object is not of the required type.
    """
    obj_hash, typ, _, blob_content = cat_file_data(cat_file_popen, blob_hash)
    if require_type and typ != require_type:
        raise GitExitingException(f"Required Git object type: '{require_type.decode()}', found: '{typ.decode()}'",
                                  exit_code=ERR_INVALID_USAGE) from ValueError(obj_hash)
    return blob_content


def cat_file_data(cat_file_popen: subprocess.Popen[bytes], blob_hash: bytes) -> tuple[bytes, bytes, bytes, bytes]:
    """
    Read git contents using a long-running batched cat-file process. Best for programmatic use.

    Spawning new ``git show`` processes can be slower and resource consuming.

    Note: ``cat_file_popen`` must pipe its ``stdin`` and ``stdout`` and run in ``bytes`` mode.

    :param cat_file_popen: long-running ``git cat-file --batch`` process in bytes mode and pipes its stdin and stdout.
    :param blob_hash: hash to be read from cat-file.
    :return: (hash, type, size, content) of the read stream.
    :raises GitExitingException: when the name is missing or ambiguous or the batch process exits early.
    """
    write_obj = blob_hash + b"\n"
    cat_file_popen_stdin: IO[bytes] = cast(IO[bytes], cat_file_popen.stdin)  # stdin is assumed to be piped
    cat_file_popen_stdout: IO[bytes] = cast(IO[bytes], cat_file_popen.stdout)  # stdout is assumed to be piped
    try:
        cat_file_popen_stdin.write(write_obj)
        cat_file_popen_stdin.flush()
        header = cat_file_popen_stdout.readline()
        if not header.endswith(b"\n"):
            raise EOFError
        result = cat_file_read(cat_file_popen_stdout, header)
        if cat_file_popen_stdout.read(1) != b"\n":
            raise EOFError
    except (OSError, EOFError) as err:
        raise GitExitingException(f"git cat-file failed while reading {blob_hash!r}") from err
    return result


def cat_file_read(stream: IO[bytes], header: bytes) -> tuple[bytes, bytes, bytes, bytes]:
    """
    ``git cat-file`` produces contents by first giving a header that contains:

    - object hash.
    - type (commit, tree, blob, ..., etc.).
    - size - the actual content is next ``size`` bytes long.

    :param stream: stream to read ``git cat-file --batch`` bytes from.
    :param header: the header line of ``git cat-file --batch``.
    :returns: (hash, type, size, content) of the read stream.
    :raises GitExitingException: when git reports the name as missing or ambiguous.
    """
    # Error replies echo the whole name (which may contain spaces) and have no body or trailing separator.
    status = header.removesuffix(b"\n")
    if status.endswith((b" missing", b" ambiguous")):
        raise GitExitingException(status.decode(errors="backslashreplace"), exit_code=ERR_INVALID_USAGE)
    obj, typ, size = header.split()
    blob_content: bytes = stream.read(int(size))
    return obj, typ, size, blob_content
# endregion


# region tree
# region query tree
_SHA1_ID_SIZE: int = 20
"""Bytes in an object id of a sha1 repository."""

_SHA256_ID_SIZE: int = 32
"""Bytes in an object id of a sha256 repository."""

_TREE_ENTRY_HEAD: re.Pattern[bytes] = re.compile(rb"([0-7]+) ([^\0]+)\0")
"""The mode and the name of a tree entry, up to its object id."""


def parse_cat_file_tree(git_cat_file_data: bytes, id_size: int = _SHA1_ID_SIZE) -> Iterable[tuple[bytes, bytes, bytes]]:
    r"""
    Parse bytes tree data.

    Typically best for parsing tree data from the stdout of a long-running cat-file query for tree.

    Examples:

      * Ids are sha1 ones by default:

        >>> list(parse_cat_file_tree(b"100644 f\x00" + b"\x11" * 20))
        [(b'100644', b'1111111111111111111111111111111111111111', b'f')]

      * A tree of a sha256 repository has 32-byte ids:

        >>> list(parse_cat_file_tree(b"100644 f\x00" + b"\x11" * 32, 32))
        [(b'100644', b'1111111111111111111111111111111111111111111111111111111111111111', b'f')]

      * The empty tree has no entries:

        >>> list(parse_cat_file_tree(b""))
        []

      * An id size of no git hash algorithm is refused at the call:

        >>> parse_cat_file_tree(b"", 40)
        Traceback (most recent call last):
        ...
        ValueError: id_size must be 20 (sha1) or 32 (sha256), not 40.

      * A malformed tree, here an id cut short, is refused while iterating:

        >>> list(parse_cat_file_tree(b"100644 f\x00" + b"\x11" * 19))
        Traceback (most recent call last):
        ...
        gitbolt.exceptions.GitExitingException: ValueError: Malformed tree entry at byte 0.

    :param git_cat_file_data: tree data in bytes format as given by ``git cat-file --batch`` for a tree query.
    :param id_size: bytes in each object id: 20 for sha1, 32 for sha256.
    :returns: iterable of (mode, sha, filename/filepath).
    :raises ValueError: at the call, when ``id_size`` is neither 20 nor 32.
    :raises GitExitingException: while iterating, with the ``ERR_DATA_FORMAT_ERR`` exit code, when the data isn't a
        well-formed tree for ``id_size``. The entries before the malformed one are given first.
    """
    if id_size not in (_SHA1_ID_SIZE, _SHA256_ID_SIZE):
        raise ValueError(f"id_size must be {_SHA1_ID_SIZE} (sha1) or {_SHA256_ID_SIZE} (sha256), not {id_size}.")
    return _iter_tree_entries(git_cat_file_data, id_size)


def _iter_tree_entries(tree_data: bytes, id_size: int) -> Iterator[tuple[bytes, bytes, bytes]]:
    """
    Iterate over the entries of a tree: see ``parse_cat_file_tree()``, which checks ``id_size`` before any iteration.

    :param tree_data: the tree's content, as git stores it.
    :param id_size: bytes in each object id.
    :returns: iterator of (mode, sha, filename).
    :raises GitExitingException: with the ``ERR_DATA_FORMAT_ERR`` exit code, when an entry is malformed.
    """
    entry_start = 0
    while entry_start < len(tree_data):
        head = _TREE_ENTRY_HEAD.match(tree_data, entry_start)
        if head is None or head.end() + id_size > len(tree_data):
            errmsg = f"Malformed tree entry at byte {entry_start}."
            raise GitExitingException(errmsg, exit_code=ERR_DATA_FORMAT_ERR) from ValueError(tree_data[entry_start:])
        mode, name = head.groups()
        entry_end = head.end() + id_size
        yield mode, tree_data[head.end():entry_end].hex().encode(), name
        entry_start = entry_end


def cat_file_tree_data(
    cat_file_popen: subprocess.Popen[bytes], tree_hash: bytes, recursive: bool = False,
    _prefix: bytes = b"",
) -> Iterable[tuple[bytes, bytes, bytes]]:
    """
    Get tree data from the stdout of a long-running cat-file query for tree hash.

    Note: ``cat_file_popen`` must pipe its ``stdin`` and ``stdout`` and run in ``bytes`` mode.

    :param cat_file_popen: long-running ``git cat-file --batch`` process in bytes mode and pipes its stdin and stdout.
    :param tree_hash: tree hash to be read from cat-file.
    :param recursive: recursively query the full tree.
    :param _prefix: prefix, useful when doing recursive tree query (only for internal use).
    :return: iterable of (mode, sha, filename).
    :raises GitExitingException: when ``tree_hash`` is not the hash of a valid git tree.
    """
    # cat-file answers with the full hex id, even when asked for an abbreviated one or a revision
    tree_id, typ, _, tree_content = cat_file_data(cat_file_popen, tree_hash)
    if typ != b"tree":
        raise GitExitingException(f"Required Git object type: 'tree', found: '{typ.decode()}'",
                                  exit_code=ERR_INVALID_USAGE) from ValueError(tree_hash)
    entries = parse_cat_file_tree(tree_content, id_size=len(tree_id) // 2)
    if not recursive:
        for mode, sha, name in entries:
            # leaf node (blob, symlink, submodule)
            yield mode, sha, name
    else:
        for mode, sha, name in entries:
            full_name = _prefix + name

            if mode == b"40000":  # directory (tree)
                # recurse into subtree
                yield from cat_file_tree_data(
                    cat_file_popen,
                    sha,
                    recursive=True,
                    _prefix=full_name + b"/",
                )
            else:
                # leaf node (blob, symlink, submodule)
                yield mode, sha, full_name


def cat_file_tree_content(cat_file_popen: subprocess.Popen[bytes], tree_hash: bytes, recursive: bool = False,
                          format_: bytes = b"%(objmode)06o %(objtype)s %(objhash)s\x09%(objpath)s") -> Iterable[bytes]:
    """
    Get tree data from the stdout of a long-running cat-file query for tree hash in the format specified.

    Note: ``cat_file_popen`` must pipe its ``stdin`` and ``stdout`` and run in ``bytes`` mode.

    Query format:

    - objmode: `100644`, `100755`, `120000`, `040000`, `160000`.
    - objtype: `blob`, `tree`, `commit`.
    - objhash: sha hash of the object.
    - objpath: full path of the object from repo root.

    Default format usage and explanation:

    - %(objmode)06o: 06-show six-chars left-padded with 0 (zeros), o - octal number.

    :param cat_file_popen: long-running ``git cat-file --batch`` process in bytes mode and pipes its stdin and stdout.
    :param tree_hash: tree hash to be read from cat-file.
    :param recursive: recursively query the full tree.
    :param format_: the format in which the queried tree data will be formatted. Follows bytes ``%`` operator
        interpolation. Defaults to the typical ``git ls-tree`` format.
    :return: iterable of tree data in the queried ``format_``.
    :raises GitExitingException: when ``tree_hash`` is not the hash of a valid git tree.
    """
    for mode, sha, filename in cat_file_tree_data(cat_file_popen, tree_hash, recursive):
        if mode == b"40000":
            # directory
            objtype = b"tree"
        elif mode == b"160000":
            # submodule
            objtype = b"commit"
        elif mode in (b"100644", b"100755", b"120000"):
            # symlnk, executable, regular files
            objtype = b"blob"
        else:
            raise GitExitingException(f"Invalid object mode: {mode.decode()}") from ValueError(tree_hash)
        objmode = int(mode, 8)
        yield format_ % {b"objmode": objmode, b"objtype": objtype, b"objhash": sha, b"objpath": filename}
# endregion


# region make tree
def mktree_tree_make(mktree_popen: subprocess.Popen[bytes], mktree_null_delimited_content: bytes) -> bytes:
    """
    Make a git tree using ``mktree`` Popen and tree data to get a git tree.

    Natively supports null-terminated tree entries or ``git mktree --batch -z`` mode.

    :param mktree_popen: long-running ``mktree --batch`` subprocess.Popen.
    :param mktree_null_delimited_content: the tree data content as taken on stdin on ``mktree --batch -z``. These
        contents are null (``\0``) delimited, without a trailing null. Empty content makes the empty tree.
    :returns: the created tree hash.
    """
    # -z ends each entry with a null and each tree with one more. The empty tree has no entry to end, and another null
    # would end a second empty tree, whose hash would be read as the next call's.
    write_obj = mktree_null_delimited_content + b"\0\0" if mktree_null_delimited_content else b"\0"
    tree_hash = single_shot_command(mktree_popen, write_obj, True)
    return tree_hash.strip()


def single_shot_command(long_running_popen: subprocess.Popen[bytes], write_obj: bytes, readline: bool) -> bytes:
    """
    Make a git tree using ``mktree`` Popen and tree data to get a git tree.

    Natively supports null-terminated tree entries or ``git mktree --batch -z`` mode.

    :param long_running_popen: long-running subprocess.Popen.
    :param write_obj: object to write to the stdin of the long-running process.
    :param readline: stop at readline or read the whole stdout.
    :returns: the created tree hash.
    """
    _popen_stdin: IO[bytes] = cast(IO[bytes], long_running_popen.stdin)  # stdin is assumed to be piped
    _popen_stdout: IO[bytes] = cast(IO[bytes], long_running_popen.stdout)  # stdout is assumed to be piped
    _popen_stdin.write(write_obj)
    _popen_stdin.flush()
    _popen_out = _popen_stdout.readline() if readline else _popen_stdout.read()
    return _popen_out


def mktree_tree_data_make(mktree_popen: subprocess.Popen[bytes], mktree_entries: Iterable[bytes]) -> bytes:
    """
    Make a git tree using ``mktree`` Popen and tree data to get a git tree.

    Natively supports null-terminated tree entries or ``git mktree --batch -z`` mode.

    :param mktree_popen: long-running ``mktree --batch`` subprocess.Popen.
    :param mktree_entries: tree entries as required by ``git mktree --batch -z`` or output by ``git ls-tree -z``. No
        entries make the empty tree.
    :returns: the created tree hash.
    """
    return mktree_tree_make(mktree_popen, b"\0".join(mktree_entries))
# endregion
# endregion

# region commit
def cat_file_commit_content(cat_file_popen: subprocess.Popen[bytes], commit_hash: bytes) -> bytes:
    """
    Get commit data as produced on stdout of a ``git cat-file --batch`` process for the querying of a particular
    commit hash.

    Spawning new ``git show`` processes can be slower and resource consuming.

    Note: ``cat_file_popen`` must pipe its ``stdin`` and ``stdout`` and run in ``bytes`` mode.

    :param cat_file_popen: long-running ``git cat-file --batch`` process in bytes mode and pipes its stdin and stdout.
    :param commit_hash: commit hash to be read from cat-file.
    :return: contents of blob hash in bytes.
    """
    return cat_file_blob_content(cat_file_popen, commit_hash, b"commit")


def cat_file_commit_data(cat_file_popen: subprocess.Popen[bytes], commit_hash: bytes,
                         lenient: bool = LENIENT) -> RawCommitBytesObj:
    """
    Get commit programmatic data as produced on stdout of a ``git cat-file --batch`` process for the querying
    of a particular commit hash.

    Spawning new ``git show`` processes can be slower and resource consuming.

    Note: ``cat_file_popen`` must pipe its ``stdin`` and ``stdout`` and run in ``bytes`` mode.

    :param cat_file_popen: long-running ``git cat-file --batch`` process in bytes mode and pipes its stdin and stdout.
    :param commit_hash: commit hash to be read from cat-file.
    :param lenient: read a bad author or committer date instead of refusing it, with a
        ``GitLenientWarning`` (see ``GitRawActor.from_commit_bytes()``). Defaults to ``LENIENT``.
    :return: ``RawCommitBytesObj`` for programmatic use.
    :raises GitExitingException: without ``lenient``, with the ``ERR_DATA_FORMAT_ERR`` exit code, when the
        date of the author or committer isn't ``<unix-seconds> <+|-HHMM>``, or is out of the range ``datetime`` can hold.
    """
    commit_cat_file_content = cat_file_commit_content(cat_file_popen, commit_hash)
    return parse_cat_file_commit_data(commit_hash, commit_cat_file_content, lenient)


def parse_cat_file_commit_data(commit_hash, commit_cat_file_content,
                               lenient: bool = LENIENT) -> RawCommitBytesObj:
    """
    Parser for a commit contents as presented by ``git cat-file --batch`` query for a commit hash.

    :param commit_hash: hash of the commit to get parsed ``cat-file`` data for.
    :param commit_cat_file_content: the ``cat-file`` commit content.
    :param lenient: read a bad author or committer date instead of refusing it, with a
        ``GitLenientWarning`` (see ``GitRawActor.from_commit_bytes()``). Defaults to ``LENIENT``.
    :returns: parsed and programmatic ``RawCommitBytesObj``.
    :raises GitExitingException: without ``lenient``, with the ``ERR_DATA_FORMAT_ERR`` exit code, when the
        date of the author or committer isn't ``<unix-seconds> <+|-HHMM>``, or is out of the range ``datetime`` can hold.
    """
    r = parse_cat_file_commit_content(commit_cat_file_content)
    commit_name = commit_hash.decode(errors="replace")
    author = GitRawActor.from_commit_bytes(r.author_val, lenient=lenient, source=f"author of commit {commit_name}")
    committer = GitRawActor.from_commit_bytes(r.committer_val, lenient=lenient,
                                              source=f"committer of commit {commit_name}")
    signature = GitRawSignature(r.signature_val) if r.signature_val else None
    return RawCommitBytesObj(commit_hash, r.tree_val, r.commit_parents_vals, author, committer, signature,
                             r.commit_message)


def parse_cat_file_commit_content(commit_cat_file_content) -> RawBytesValsOfCommit:
    """
    Parser for a commit contents as presented by ``git cat-file --batch`` query for a commit hash.

    Examples:

    Simple commit:

    >>> _simple_commit_content = b\"\"\"tree df1a4e54e5c3db0fb50b83dfab9750250b6aea1b
    ... parent b0086231746c37e198f4616f09cf697714f2033e
    ... author Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1780213058 +0530
    ... committer Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1780213152 +0530
    ...
    ... session: add doctests to `Actor.from_commit_bytes()`
    ... \"\"\"
    >>> _parsed_simple_commit_content = parse_cat_file_commit_content(_simple_commit_content)
    >>> assert _parsed_simple_commit_content.tree_val == b"df1a4e54e5c3db0fb50b83dfab9750250b6aea1b"
    >>> assert _parsed_simple_commit_content.commit_parents_vals == [b"b0086231746c37e198f4616f09cf697714f2033e"]
    >>> assert _parsed_simple_commit_content.author_val == b"Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1780213058 +0530"
    >>> assert _parsed_simple_commit_content.committer_val == b"Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1780213152 +0530"
    >>> assert _parsed_simple_commit_content.signature_val is None
    >>> assert _parsed_simple_commit_content.commit_message == b"session: add doctests to `Actor.from_commit_bytes()`\\n"

    Multiple parents:

    >>> _multiple_parent_commit = b\"\"\"tree 9b708a0877812922f43db4ddbc87196754937033
    ... parent 3622f225ac320c9eece4c5319c89a00661cbcb39
    ... parent b6f3199b6866a0522c6fe4eaf07cf4515ac1d8fd
    ... parent deadbeefabcdefbeefdead1234566789beefeedd
    ... author Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779643218 +0530
    ... committer Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779643218 +0530
    ...
    ... Introduce `Popen`
    ...
    ... Merge branch 'feat/run-and-popen/main' into develop
    ...
    ... - Introduced `Popen` interface in runner.
    ... - Introduced `Popen` interface in UncheckedSubcmd.
    ... \"\"\"
    >>> _parsed_multi_parent_commit = parse_cat_file_commit_content(_multiple_parent_commit)
    >>> assert _parsed_multi_parent_commit.tree_val == b"9b708a0877812922f43db4ddbc87196754937033"
    >>> assert _parsed_multi_parent_commit.commit_parents_vals == [b"3622f225ac320c9eece4c5319c89a00661cbcb39", b"b6f3199b6866a0522c6fe4eaf07cf4515ac1d8fd", b"deadbeefabcdefbeefdead1234566789beefeedd"]
    >>> assert _parsed_multi_parent_commit.author_val == b"Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779643218 +0530"
    >>> assert _parsed_multi_parent_commit.committer_val == b"Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779643218 +0530"
    >>> assert _parsed_multi_parent_commit.signature_val is None
    >>> assert _parsed_multi_parent_commit.commit_message == b"Introduce `Popen`\\n\\nMerge branch 'feat/run-and-popen/main' into develop\\n\\n- Introduced `Popen` interface in runner.\\n- Introduced `Popen` interface in UncheckedSubcmd.\\n"

    GPG Signed commit:

    >>> _gpg_signed_commit = b\"\"\"tree e26c61179203eea2b5c6a14dfff31621b74654c7
    ... parent d7d8d6f79017c5d574e3c4ac519c855b7cec33e2
    ... author Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779877779 +0530
    ... committer Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779877779 +0530
    ... gpgsig -----BEGIN PGP SIGNATURE-----
    ...
    ...  iHUEABYKAB0WIQRBZelV8q2CQXy8Vg8vtl2qydHBMAUCahbHsAAKCRAvtl2qydHB
    ...  MNrAAP9ZYoOfzSHJsnNsocCxqdf0K5Dh0mWbo9hUAYtsKlv/HQEAi8J/jYBqY9lz
    ...  s6M7/A1YuKWMigDLTbMmjRg6uUgHOAM=
    ...  =5rmu
    ...  -----END PGP SIGNATURE-----
    ...
    ... Releasing `0.0.0.dev18`
    ...
    ... - `GitSession` improved.
    ... - `GitSession` reexported in `gitbolt`.
    ... - Popen no longer unbuffered.
    ... - Sessions by default are in `bytes` mode and pipe their `stdin` and `stdout`.
    ...
    ... - `GitSession` now returns `Self` on `__enter__()`. Glad caught early.
    ... - Utilities for git subprocess commands and Popen(s).
    ...
    ... Signed-off-by: Suhas Krishna Srivastava <suhas.srivastava@vaastav.tech>
    ... \"\"\"
    >>> _parsed_gpg_sig_commit = parse_cat_file_commit_content(_gpg_signed_commit)
    >>> assert _parsed_gpg_sig_commit.tree_val == b"e26c61179203eea2b5c6a14dfff31621b74654c7"
    >>> assert _parsed_gpg_sig_commit.commit_parents_vals == [b"d7d8d6f79017c5d574e3c4ac519c855b7cec33e2"]
    >>> assert _parsed_gpg_sig_commit.author_val == b"Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779877779 +0530"
    >>> assert _parsed_gpg_sig_commit.committer_val == b"Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779877779 +0530"
    >>> assert _parsed_gpg_sig_commit.signature_val == b"-----BEGIN PGP SIGNATURE-----\\n\\niHUEABYKAB0WIQRBZelV8q2CQXy8Vg8vtl2qydHBMAUCahbHsAAKCRAvtl2qydHB\\nMNrAAP9ZYoOfzSHJsnNsocCxqdf0K5Dh0mWbo9hUAYtsKlv/HQEAi8J/jYBqY9lz\\ns6M7/A1YuKWMigDLTbMmjRg6uUgHOAM=\\n=5rmu\\n-----END PGP SIGNATURE-----"
    >>> assert _parsed_gpg_sig_commit.commit_message == b"Releasing `0.0.0.dev18`\\n\\n- `GitSession` improved.\\n- `GitSession` reexported in `gitbolt`.\\n- Popen no longer unbuffered.\\n- Sessions by default are in `bytes` mode and pipe their `stdin` and `stdout`.\\n\\n- `GitSession` now returns `Self` on `__enter__()`. Glad caught early.\\n- Utilities for git subprocess commands and Popen(s).\\n\\nSigned-off-by: Suhas Krishna Srivastava <suhas.srivastava@vaastav.tech>\\n"

    No message commit:

    >>> _no_msg_commit = b\"\"\"tree e26c61179203eea2b5c6a14dfff31621b74654c7
    ... parent d7d8d6f79017c5d574e3c4ac519c855b7cec33e2
    ... author Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779877779 +0530
    ... committer Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779877779 +0530
    ...
    ... \"\"\"
    >>> _parsed_no_msg_commit = parse_cat_file_commit_content(_no_msg_commit)
    >>> assert _parsed_no_msg_commit.tree_val == b"e26c61179203eea2b5c6a14dfff31621b74654c7"
    >>> assert _parsed_no_msg_commit.commit_parents_vals == [b"d7d8d6f79017c5d574e3c4ac519c855b7cec33e2"]
    >>> assert _parsed_no_msg_commit.author_val == b"Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779877779 +0530"
    >>> assert _parsed_no_msg_commit.committer_val == b"Suhas Krishna Srivastava <suhasCanDoSo@gmail.com> 1779877779 +0530"
    >>> assert _parsed_no_msg_commit.signature_val is None
    >>> assert _parsed_no_msg_commit.commit_message == b""

    No parent commit:

    >>> _no_parent_commit = b\"\"\"tree 28f8877d1952f06b6e22c2d57522796dfa62e145
    ... author Suhas Krishna Srivastava <suhas.srivastava@vaastav.tech> 1747405354 +0530
    ... committer GitHub <noreply@github.com> 1747405354 +0530
    ... gpgsig -----BEGIN PGP SIGNATURE-----
    ...
    ...  wsFcBAABCAAQBQJoJ0oqCRC1aQ7uu5UhlAAABbQQAKnq3HAThX2whGmo4+u5Czg/
    ...  AybUlY396eoUd9JMoPF+E8+BVWe4ulVmbnWkPBW4iEUtqJzeNA9ULPNnMYMa1Dtu
    ...  iu+IbMt3hh5FuLVtpA+92V9U+0RwpwYjX48dDeVfAWMz9QsI1z4SMUPZmyb7cV2J
    ...  oAcStdGLPhZGa0RSRxFm+KuoZRCWSJ65a8HYpR0zI8sKvTZaFrS+ItxtvALkMBL7
    ...  dsbdbTNtyPrdqYFhA7BNe7cisd5Avob01CMkV3aPwLFKtFdtS7WPLwwR0fXhOLZV
    ...  DiYe7Tu+NrVcQJe1QLjkek4DnaN0ph4Xyi/K0CW4FJZ4vXIUI99Z9FP0QKiEX7bN
    ...  XWyBchwwqFiE17PcSkLOLX0VUCIYdF0w6pj4AzNpSn8PY0jEg0FLbnfj+ZDfBhxl
    ...  cUvh0obhnxdd4BafqzWSJPpzhCwx3NjkuNA1464BcerCTy7XkNxPtYyTDfLWD12x
    ...  PVRKAqhm/z2yHyP93maRYY9R/Qvx7n5XJBFh+5w66e3Gvb+RaQQ8HcyJKbz+I/PJ
    ...  tSRRAm1ROTnCLdWzjzimbOT4agKgwG53HqeaRLzqteu+lTr64LH5ZZZkAUd9v+C9
    ...  cJb41OV3hHdP0+evTn471JU7YQlCYiQK+Ps04TsUX1MwRgoNq1+znk27PK7B1XUF
    ...  21sfF75JL4q7VsU/dpCU
    ...  =0m4k
    ...  -----END PGP SIGNATURE-----
    ...
    ...
    ... Initial commit\"\"\"
    >>> _parsed_no_parent_commit = parse_cat_file_commit_content(_no_parent_commit)
    >>> assert _parsed_no_parent_commit.tree_val == b"28f8877d1952f06b6e22c2d57522796dfa62e145"
    >>> assert _parsed_no_parent_commit.commit_parents_vals == []
    >>> assert _parsed_no_parent_commit.author_val == b"Suhas Krishna Srivastava <suhas.srivastava@vaastav.tech> 1747405354 +0530"
    >>> assert _parsed_no_parent_commit.committer_val == b"GitHub <noreply@github.com> 1747405354 +0530"
    >>> assert _parsed_no_parent_commit.commit_message == b"\\nInitial commit"
    >>> assert _parsed_no_parent_commit.signature_val == b"-----BEGIN PGP SIGNATURE-----\\n\\nwsFcBAABCAAQBQJoJ0oqCRC1aQ7uu5UhlAAABbQQAKnq3HAThX2whGmo4+u5Czg/\\nAybUlY396eoUd9JMoPF+E8+BVWe4ulVmbnWkPBW4iEUtqJzeNA9ULPNnMYMa1Dtu\\niu+IbMt3hh5FuLVtpA+92V9U+0RwpwYjX48dDeVfAWMz9QsI1z4SMUPZmyb7cV2J\\noAcStdGLPhZGa0RSRxFm+KuoZRCWSJ65a8HYpR0zI8sKvTZaFrS+ItxtvALkMBL7\\ndsbdbTNtyPrdqYFhA7BNe7cisd5Avob01CMkV3aPwLFKtFdtS7WPLwwR0fXhOLZV\\nDiYe7Tu+NrVcQJe1QLjkek4DnaN0ph4Xyi/K0CW4FJZ4vXIUI99Z9FP0QKiEX7bN\\nXWyBchwwqFiE17PcSkLOLX0VUCIYdF0w6pj4AzNpSn8PY0jEg0FLbnfj+ZDfBhxl\\ncUvh0obhnxdd4BafqzWSJPpzhCwx3NjkuNA1464BcerCTy7XkNxPtYyTDfLWD12x\\nPVRKAqhm/z2yHyP93maRYY9R/Qvx7n5XJBFh+5w66e3Gvb+RaQQ8HcyJKbz+I/PJ\\ntSRRAm1ROTnCLdWzjzimbOT4agKgwG53HqeaRLzqteu+lTr64LH5ZZZkAUd9v+C9\\ncJb41OV3hHdP0+evTn471JU7YQlCYiQK+Ps04TsUX1MwRgoNq1+znk27PK7B1XUF\\n21sfF75JL4q7VsU/dpCU\\n=0m4k\\n-----END PGP SIGNATURE-----"

    Note: strips commit message.

    :param commit_cat_file_content: commit content as presented by ``git cat-file -p <commit-hash>``.
    :returns: (tree-hash, commit-parents, author-info, committer-info, commit-signature, commit-message).
    :raises GitExitingException: if required fields like ``tree``, ``author`` and ``committer`` are not found in the
        commit contents.
    """
    # TODO: Make sure commit message and signature new-lines match the original commits.
    #  This can be achieved by deliberately creating commits and matching their commit hashes.
    commit_parents: list[bytes] = []
    curr_bytes_ptr = 0
    tree_found, tree_val, curr_bytes_ptr = query_bytes_range(commit_cat_file_content, curr_bytes_ptr, b"tree", b" ",
                                                             b"\n", False)
    if not tree_val:
        raise GitExitingException("No tree found on commit", exit_code=ERR_DATA_FORMAT_ERR) from KeyError("tree")
    # region collect parent commit id(s)
    while True:
        parent_found, parent_val, curr_bytes_ptr = query_bytes_range(commit_cat_file_content, curr_bytes_ptr, b"parent",
                                                                     b" ", b"\n", False)
        if not parent_found or not parent_val:
            break
        commit_parents.append(parent_val)
    # endregion
    author_found, author_val, curr_bytes_ptr = query_bytes_range(commit_cat_file_content, curr_bytes_ptr, b"author",
                                                                 b" ", b"\n", False)
    if not author_val:
        raise GitExitingException("No author data found in commit", exit_code=ERR_DATA_FORMAT_ERR) \
            from KeyError("author")
    committer_found, committer_val, curr_bytes_ptr = query_bytes_range(commit_cat_file_content, curr_bytes_ptr,
                                                                       b"committer", b" ", b"\n", False)
    if not committer_val:
        raise GitExitingException("No committer data found in commit", exit_code=ERR_DATA_FORMAT_ERR) \
            from KeyError("committer")
    gpg_sig_found, gpg_sig_val, curr_bytes_ptr = query_bytes_range(commit_cat_file_content, curr_bytes_ptr, b"gpgsig",
                                                                   b" -----BEGIN PGP SIGNATURE-----",
                                                                   b"-----END PGP SIGNATURE-----\n", True)
    gpg_sigval = sanitize_sig_bytes(gpg_sig_val) if gpg_sig_val else None
    ssh_sig_found, ssh_sig_val, curr_bytes_ptr = query_bytes_range(commit_cat_file_content, curr_bytes_ptr, b"gpgsig",
                                                                   b" -----BEGIN SSH SIGNATURE-----",
                                                                   b"-----END SSH SIGNATURE-----\n", True)
    ssh_sigval = sanitize_sig_bytes(ssh_sig_val) if ssh_sig_val else None
    curr_bytes_ptr += 1  # include \n as commit message starts after that.
    commit_message = commit_cat_file_content[curr_bytes_ptr:]
    return RawBytesValsOfCommit(tree_val, commit_parents, author_val, committer_val, gpg_sigval or ssh_sigval,
                                commit_message, )


def sanitize_sig_bytes(signature: bytes) -> bytes:
    return b"\n".join(line.strip() for line in signature.splitlines())

def sanitize_gpg_signature(gpg_signature: bytes) -> GPGGitRawSignature:
    return GPGGitRawSignature(sanitize_sig_bytes(gpg_signature))

def sanitize_ssh_signature(ssh_signature: bytes) -> SSHGitRawSignature:
    return SSHGitRawSignature(sanitize_sig_bytes(ssh_signature))


def query_bytes_range(bytes_content: bytes, curr_bytes_ptr: int, key_to_query: bytes,
                      val_begin: bytes, val_end: bytes, keep_ends: bool) -> tuple[bool, bytes | None, int]:
    """
    Query the bytes content for value to a specific key. Is helpful to the caller either when key is found or when
    not found by returning the next-pointer to look for.

    :param bytes_content: contents to search keys into.
    :param key_to_query: the key to query in the bytes content.
    :param curr_bytes_ptr: integer index (or pointer) to start looking for the ``key_to_query``.
    :param val_begin: the beginning bytes of the value.
    :param val_end: the ending bytes of the value.
    :param keep_ends: include the ``val_begin`` and ``val_end`` bytes in the returned and found value.
    :returns: (found, value, pointer-after-value-ends) or (not-found, null, unchanged-passed-current-bytes-pointer)
    """
    interest_bytes = bytes_content[curr_bytes_ptr:]
    if not interest_bytes.startswith(key_to_query):
        return False, None, curr_bytes_ptr
    interest_bytes = interest_bytes[len(key_to_query):]
    val_start_index = interest_bytes.find(val_begin) # including val start
    val_end_index = interest_bytes.find(val_end) + len(val_end)    # including val end
    curr_bytes_ptr += len(key_to_query)+val_end_index
    if not keep_ends:
        val_start_index += len(val_begin)   # excluding val start
        val_end_index -= len(val_end)       # excluding val end
    value = interest_bytes[val_start_index: val_end_index]
    return True, value, curr_bytes_ptr


def query_line(key: bytes, line: bytes, kv_delim: bytes = b" ") -> tuple[bool, bytes]:
    """
    Query a line from stream for a particular key and return the found value till the line ends.

    :param key: key to query.
    :param line: line to search key into.
    :param kv_delim: delimiter between the key and the value.
    :returns: (found, found-value) or (not-found, line)
    """
    if line.startswith(key):
        _, value = line.split(kv_delim, 1)
        return True, value
    else:
        return False, line
# endregion


if __name__ == "__main__":
    import gitbolt
    import time

    git = gitbolt.get_git_command()
    # region GitSession approach
    start = time.perf_counter()
    with git.session(
        cat_file1=["cat-file", "--batch"],
        cat_file2=["cat-file", "--batch"],
        mktree=["mktree", "--batch", "-z"]
    ) as ses:
        for mode_, sha_, name_ in cat_file_tree_data(ses.commands.cat_file1, b"HEAD^{tree}", True):
            print(mode_, sha_, name_)
        print("+" * 40)
        print(cat_file_blob_content(ses.commands.cat_file2, b"9854cb4d432a881f59d38582791cf2636e7819d9"))

        print("*"*40)
        tree_of_head: list[bytes] = []
        for tree_line in cat_file_tree_content(ses.commands.cat_file1, b"HEAD^{tree}"):
            print(tree_line.decode())
            tree_of_head.append(tree_line)
        tree_of_head_1: list[bytes] = []
        for tree_line in cat_file_tree_content(ses.commands.cat_file1, b"HEAD~1^{tree}"):
            tree_of_head_1.append(tree_line)
        # make tree
        print("#"*40)
        _tree_hash = mktree_tree_make(ses.commands.mktree, b"\0".join(tree_of_head))
        print("head tree hash: ", _tree_hash)
        print("#"*40)
        _tree_hash_1 = mktree_tree_make(ses.commands.mktree, b"\0".join(tree_of_head_1))
        print("head~1 tree hash: ", _tree_hash_1)

    end = time.perf_counter()
    print(f"Session Elapsed time: {end - start:0.4f} seconds")
    # endregion

    print("="*40)
    # region Per-process call approach
    start = time.perf_counter()
    head_tree_out = git.subcmd_unchecked().run(["cat-file", "-p", "HEAD^{tree}"], text=False).stdout.splitlines()
    for head_tree in head_tree_out:
        print(head_tree)
    print("+" * 40)
    print(git.subcmd_unchecked().run(["cat-file", "-p", "9854cb4d432a881f59d38582791cf2636e7819d9"], text=False).stdout)
    end = time.perf_counter()
    print(f"Subcmd Elapsed time: {end - start:0.4f} seconds")

    session = git.session(
        cat_file=["cat-file", "--batch"],
        for_each_ref_contains=["for-each-ref", "--stdin"],
        rev_list_contains=["rev-list", "--stdin"],
    )
    with session as ses:
        print(cat_file_commit_data(ses.commands.cat_file, b"d7d8d6f79017c5d574e3c4ac519c855b7cec33e2"))
        print(cat_file_commit_data(ses.commands.cat_file, b"HEAD"))
        print(single_shot_command(ses.commands.rev_list_contains, b"develop\n\n", False))
        # print(single_shot_command(ses.commands.rev_list_contains, b"develop\n\n", False))
    print(cat_file_commit_data(ses.commands.cat_file, b"a744fefd4eaf1a0139ae3c85f713a1a963563cc3"))
    print("$"*40)
    with session as ses:
        print(cat_file_commit_data(ses.commands.cat_file, b"d7d8d6f79017c5d574e3c4ac519c855b7cec33e2"))
        print(cat_file_commit_data(ses.commands.cat_file, b"HEAD"))
        print(cat_file_commit_data(ses.commands.cat_file, b"a744fefd4eaf1a0139ae3c85f713a1a963563cc3"))
        print(single_shot_command(ses.commands.rev_list_contains, b"develop\n\n", False))
    # endregion

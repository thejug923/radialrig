"""Transaction core for the authoring write path.

The substrate the three verbs in SPEC-3 (docs/spec-authoring-tools.md)
are built on, ruled by D-18. It knows nothing about rulings, modes or
archive entries: it takes a set of file operations, proves they add no
validator failure, and lands them all or lands none.

Parsing and truth selection come from doc_core; the checks come from
validate_docs. Neither is reimplemented here (D-18 constraint 7).

Four properties this module owns:

  1. Validate on a copy, write after (D-18 constraint 2). The working
     tree is never the place a change is tried out.
  2. All paths or none (constraint 3). A failure part-way through
     restores every touched path to its prior bytes.
  3. The gate is delta-based (SPEC-3 section 2). A failure the corpus
     already had does not block a change that did not cause it.
  4. No delete is representable. The operations are Write and Move; the
     type system carries constraint 1 rather than a check
     (D-06, docs/decisions/D-06-stable-identifiers.md).

One write is the transaction's own: a Move repoints the links that files
already under `docs/archive/` hold to its source, so a retirement does
not break its own history entries (D-18 constraint 5). That rewrite
changes link targets and nothing else, and it is the one write over an
archive file the transaction allows.

No function here runs git except through validate_docs.git_head_baseline,
which reads and never writes. Committing is the reviewer's (constraint 4).
"""

from __future__ import annotations

import datetime as dt
import posixpath
import re
import shutil
import tempfile
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from radialrig.doc_core import _FENCE_RE, _SPAN_RE, LINK_RE, read_governed
from radialrig.validate_docs import BaselineUnavailable, git_head_baseline, validate

DOCS = "docs"
GOVERNED_DIRS = ("docs/decisions/", "docs/plans/", "docs/archive/")
ARCHIVE = "docs/archive/"


# --- Operations --------------------------------------------------------
#
# There is no Remove. A record leaves a path only by arriving at another
# one, so a verb cannot delete a record even by mistake.

@dataclass(frozen=True)
class Write:
    """Create a path, or replace the whole text at one."""
    path: str
    text: str


@dataclass(frozen=True)
class Move:
    """Move a record to another path, rewriting it there.

    A move always carries new text: SPEC-1 section 6 requires the archive
    voice, so the text at the destination is never the text at the source.
    """
    src: str
    dst: str
    text: str


Op = Write | Move


# --- Results (SPEC-3 section 7) ----------------------------------------

@dataclass(frozen=True)
class Applied:
    kind: str = field(default="applied", init=False)
    paths: tuple[str, ...] = ()
    inherited: tuple[str, ...] = ()


@dataclass(frozen=True)
class Rejected:
    kind: str = field(default="rejected", init=False)
    failures: tuple[str, ...] = ()
    paths: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class TxnError:
    kind: str = field(default="error", init=False)
    message: str = ""


Result = Applied | Rejected | TxnError


# --- Path rules --------------------------------------------------------

def is_governed_path(rel: str) -> bool:
    """True when the validator would see a file at this path.

    A write the validator cannot see is an ungoverned write wearing a
    governed path, so the transaction refuses one rather than landing a
    file no check will ever read. The authoring server asks the same
    question of a file another branch holds (SPEC-3 section 6).
    """
    if rel.startswith(f"{DOCS}/spec") and rel.endswith(".md") and "/" not in rel[5:]:
        return True
    return rel.endswith(".md") and rel.startswith(GOVERNED_DIRS)


def _check_paths(root: Path, ops: Sequence[Op]) -> str | None:
    """The structural complaint about this operation set, or None.

    These are malformed calls, not rejected changes: nothing about the
    corpus would make them valid (SPEC-3 section 7).
    """
    if not ops:
        return "no operations"

    targets: list[str] = []
    sources: list[str] = []
    for op in ops:
        paths = [op.path] if isinstance(op, Write) else [op.src, op.dst]
        for rel in paths:
            if rel != rel.strip() or "\\" in rel or rel.startswith("/"):
                return f"path '{rel}' is not a clean root-relative posix path"
            if ".." in Path(rel).parts:
                return f"path '{rel}' escapes the corpus root"
            if not is_governed_path(rel):
                return f"path '{rel}' is outside the governed layout"
        if isinstance(op, Write):
            targets.append(op.path)
        else:
            if op.src == op.dst:
                return f"move source and destination are the same path: '{op.src}'"
            if not (root / op.src).is_file():
                return f"move source '{op.src}' does not exist"
            targets.append(op.dst)
            sources.append(op.src)

    for rel, n in Counter(targets).items():
        if n > 1:
            return f"path '{rel}' is written by {n} operations"
    clash = set(sources) & set(targets)
    if clash:
        return f"path '{sorted(clash)[0]}' is both moved away and written"
    return None


def _archive_overwrite(
    root: Path,
    baseline: dict[str, dict[str, str]],
    ops: Sequence[Op],
    relinked: frozenset[str] = frozenset(),
) -> str | None:
    """The complaint for a change that would write over a file under
    `docs/archive/`, or None.

    No verb rewrites a file there: SPEC-1 sections 8.1 to 8.3 each put a
    new file into the archive. A Write's path or a Move's destination
    that names a file on disk whose bytes decode, or a key git HEAD
    carries, is refused before anything is staged, so an uncommitted
    entry is never replaced with no git copy to restore. A file there
    that does not decode holds no record a reader can see; a write at its
    path is its repair, and stays open. The one exception is `relinked`:
    the paths _relink_ops rewrote, whose only change is a link target.
    """
    for op in ops:
        rel = op.path if isinstance(op, Write) else op.dst
        if not rel.startswith(ARCHIVE) or rel in relinked:
            continue
        live = root / rel
        if live.is_file():
            if read_governed(live) is None:
                continue  # the repair case, whether or not HEAD carries it
            held = "already holds a file"
        elif rel in baseline:
            # git_head_baseline keys the files it finds on disk, so this
            # branch answers a caller that passes a baseline of its own.
            held = "is carried by git HEAD"
        else:
            continue
        return (
            f"path '{rel}' {held}, and a file under {ARCHIVE} is never "
            "written over: SPEC-1 section 8 puts a new file there (D-18 "
            "constraint 3). Choose a path no file holds, or make the change "
            "by a direct edit under SPEC-1 section 8."
        )
    return None


def _blank_code(text: str) -> str:
    """`text` with fenced blocks and inline code spans blanked, its length kept.

    `strip_code` removes them, and C4 reads what is left. Blanking finds
    the same links at their own offsets in the file, so a rewrite can
    replace a target and keep every other byte.
    """
    def blank(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group())

    return _SPAN_RE.sub(blank, _FENCE_RE.sub(blank, text))


def _relinked(rel: str, raw: str, moves: dict[str, str]) -> str:
    """`raw`, the file at `rel` as it sits on disk, with each link into a
    key of `moves` pointing at that key's value. A fragment and every other
    character stay, line endings included.

    A target is read as C4 reads it: in the text `read_governed` returns,
    whose line endings are LF, the part before `#`, stripped, and taken
    relative to the file's folder. Each target found there is replaced at
    its own place in `raw`, so a CRLF file stays CRLF.
    """
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    base = posixpath.dirname(rel)
    spans: list[tuple[int, int, str]] = []
    for m in LINK_RE.finditer(_blank_code(text)):
        start, end = m.span(1)
        path = text[start:end].split("#")[0]
        target = path.strip()
        if not target or "\\" in target or ":" in target or target.startswith("/"):
            continue
        dst = moves.get(posixpath.normpath(posixpath.join(base, target)))
        if dst is None:
            continue
        at = start + path.index(target)
        # Both rooted, so relpath never reads the working folder.
        spans.append((at, at + len(target), posixpath.relpath("/" + dst, "/" + base)))
    if not spans:
        return raw
    # The offset in `raw` of each character of `text`, and of its end.
    where: list[int] = []
    i = 0
    while i < len(raw):
        where.append(i)
        i += 2 if raw.startswith("\r\n", i) else 1
    where.append(len(raw))
    parts: list[str] = []
    last = 0
    for start, end, new in spans:
        parts += [raw[last:where[start]], new]
        last = where[end]
    return "".join(parts) + raw[last:]


def _relink_ops(root: Path, ops: Sequence[Op]) -> list[Write]:
    """A Write for each file already under `docs/archive/` that links to a
    Move's source, with those links pointing at the Move's destination.

    A retirement moves a record into the archive, and its history entries,
    or any archived file, may link to the path it leaves. Without this
    each such link fails C4 and the move is rejected, and no verb could
    repair an archive file first. A file another operation writes, or one
    whose bytes do not decode, is left to that operation and to C4.
    """
    moves = {op.src: op.dst for op in ops if isinstance(op, Move)}
    archive = root / ARCHIVE
    if not moves or not archive.is_dir():
        return []
    taken = set(targets(ops)) | set(moves)
    out: list[Write] = []
    for path in sorted(archive.rglob("*.md")):
        rel = path.relative_to(root).as_posix()
        if rel in taken or not path.is_file():
            continue
        try:
            # The bytes as they are: `read_governed` would turn CRLF into
            # LF, and the rewrite would then change every line ending.
            raw = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        new = _relinked(rel, raw, moves)
        if new != raw:
            out.append(Write(rel, new))
    return out


# --- Applying ----------------------------------------------------------

def _write_file(path: Path, text: str) -> None:
    """Write UTF-8 with LF endings, whatever the platform prefers.

    Tests monkeypatch this to inject a mid-transaction failure.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def _perform(root: Path, ops: Sequence[Op]) -> None:
    """Apply every operation, or restore every touched path and re-raise."""
    touched: list[str] = []
    for op in ops:
        touched.extend([op.path] if isinstance(op, Write) else [op.src, op.dst])
    prior: dict[str, bytes | None] = {}
    for rel in touched:
        p = root / rel
        prior[rel] = p.read_bytes() if p.is_file() else None

    try:
        for op in ops:
            if isinstance(op, Write):
                _write_file(root / op.path, op.text)
            else:
                _write_file(root / op.dst, op.text)
                (root / op.src).unlink()
    except BaseException:
        for rel, blob in prior.items():
            p = root / rel
            if blob is None:
                if p.is_file():
                    p.unlink()
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(blob)
        raise


def _stage_copy(root: Path, tmp: Path, ops: Sequence[Op]) -> Path:
    """A copy of `docs/` with the change applied. The live tree is untouched.

    Nothing outside `docs/` is copied: `validate` looks a link target there
    up in the live tree, which no verb writes.
    """
    copy = tmp / "corpus"
    # `shutil.copy` keeps content and mode bits and skips the timestamps
    # `copy2` would also copy, which no check reads.
    shutil.copytree(root / DOCS, copy / DOCS, copy_function=shutil.copy)
    _perform(copy, ops)
    return copy


def _baseline_for_copy(
    baseline: dict[str, dict[str, str]], ops: Sequence[Op]
) -> dict[str, dict[str, str]]:
    """The baseline re-keyed for the copy, so a moved record keeps its past.

    C5 compares by path. Without this a retirement would look like a brand
    new file at the archive path, and the in-force-to-archived transition
    and the `id` behind it would go unchecked.
    """
    moved = dict(baseline)
    for op in ops:
        if isinstance(op, Move) and op.src in baseline:
            if op.dst in baseline:
                # Re-keying here would hide the standing record's id from
                # C5. _archive_overwrite refuses such a move before this
                # runs, so a live call never reaches this line.
                raise ValueError(
                    f"move destination '{op.dst}' already has a baseline entry"
                )
            moved[op.dst] = baseline[op.src]
    return moved


def _rekey(lines: Sequence[str], ops: Sequence[Op]) -> list[str]:
    """`lines` with every Move's source path rewritten to its destination.

    Failure lines carry the path, so a moved record's inherited failure
    would vanish at the source and reappear at the destination, counted
    as added. The same mapping _baseline_for_copy applies to baseline
    keys applies here to the line's key: the path in the validator's
    `CHECK (name) <path>:` prefix. Message text is left as it is, so
    another record's line that quotes the moved path keeps it.
    """
    out = list(lines)
    for op in ops:
        if isinstance(op, Move):
            key = re.compile(rf"^(C\d \([^)]+\) ){re.escape(op.src)}: ")
            dst = op.dst
            out = [key.sub(lambda m: f"{m.group(1)}{dst}: ", line) for line in out]
    return out


def targets(ops: Sequence[Op]) -> tuple[str, ...]:
    """The paths `ops` would write, sorted: a Write's path, a Move's destination."""
    return tuple(sorted(op.path if isinstance(op, Write) else op.dst for op in ops))


def _take(lines: Sequence[str], budget: Counter) -> tuple[str, ...]:
    """The lines of `lines` drawn against `budget`, in order, each counted once.

    Failure lines are compared whole and can legitimately repeat, so the
    delta is a multiset difference rather than a set one.
    """
    left = Counter(budget)
    out: list[str] = []
    for line in lines:
        if left[line]:
            left[line] -= 1
            out.append(line)
    return tuple(out)


def apply_change(
    root: Path,
    ops: Sequence[Op],
    today: dt.date | None = None,
) -> Result:
    """Validate `ops` on a copy of the corpus, then land all of them or none.

    Returns Applied, Rejected or TxnError (SPEC-3 section 7). A Rejected
    or TxnError result has written nothing. The archive files a Move
    relinks are among the paths either result names.
    """
    root = Path(root).resolve()
    complaint = _check_paths(root, ops)
    if complaint:
        return TxnError(message=complaint)
    relinks = _relink_ops(root, ops)
    ops = [*ops, *relinks]

    try:
        baseline = git_head_baseline(root)
    except BaselineUnavailable as exc:
        return TxnError(
            message=(
                f"{exc}; C5 cannot run, and D-18 constraint 2 requires "
                "C1-C7 on the copy"
            )
        )
    complaint = _archive_overwrite(
        root, baseline, ops, frozenset(w.path for w in relinks),
    )
    if complaint:
        return TxnError(message=complaint)

    today = today or dt.date.today()
    before = _rekey(validate(root, today, baseline=baseline), ops)

    with tempfile.TemporaryDirectory(prefix="doc-txn-") as tmpdir:
        copy = _stage_copy(root, Path(tmpdir), ops)
        after = validate(
            copy, today, baseline=_baseline_for_copy(baseline, ops), outside=root,
        )

    paths = targets(ops)
    added = _take(after, Counter(after) - Counter(before))
    if added:
        return Rejected(
            failures=added,
            paths=paths,
            reason=f"the change adds {len(added)} validator failure(s)",
        )

    _perform(root, ops)
    return Applied(paths=paths, inherited=_take(after, Counter(before)))

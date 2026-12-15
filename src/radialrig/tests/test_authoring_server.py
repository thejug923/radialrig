"""Verb tests for the authoring server (SPEC-3, PLAN-0003 Phase 3).

Run:  uv run --with pytest --with "mcp>=2,<3" pytest src/radialrig/tests/test_authoring_server.py -q

The three verbs run end to end against a fixture corpus. Every verb is
checked for git isolation: HEAD unmoved, index empty, change present in
the working tree only (D-18 constraint 4).
"""

from __future__ import annotations

import asyncio
import datetime as dt
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from radialrig import authoring_server as a
from radialrig import doc_txn as txn
from radialrig import validate_docs as v
from radialrig.doc_core import parse_frontmatter
from radialrig.tests.helpers import blobs, isolate

# Raised from 2,500 by owner ruling 2026-09-05, and to 4,000 by owner
# ruling 2026-11-13 (SPEC-3, D-18 constraint 6).
SCHEMA_BUDGET = 4000

# The sentence a person approves (PLAN-0012 phase 2). Every call carries one.
S = "The test record now rules what the test needs."

# The date the verbs reason with here, pinned as test_doc_txn pins its own:
# every fixture date below is measured against this one, never the clock.
TODAY = dt.date(2026, 8, 15)


def record(
    rid: str = "D-90",
    status: str = "in-force",
    grade: str = "decided",
    last_verified: str = "2026-08-01",
    replaced_by: str = "none",
    depends_on: str | None = None,
    first_line: str | None = None,
    ruling: str = "Test.",
    tail: str = "",
) -> str:
    fields = {
        "id": rid, "title": "Test record", "type": "decision",
        "status": status, "grade": grade, "owner": "tester",
        "scope": "test scope", "effective": "2026-08-01",
        "last-verified": last_verified,
        "supersedes": "none", "replaced-by": replaced_by,
        "depends-on": "none",
    }
    if depends_on:
        fields["depends-on"] = depends_on
    fm = "\n".join(f"{k}: {v}" for k, v in fields.items())
    first = first_line if first_line is not None else f"**Status: {status}.**"
    return f"---\n{fm}\n---\n\n{first}\n\n## Ruling\n\n{ruling}\n{tail}"


def archived_text(rid: str, replaced_by: str = "none", last_verified: str = "2026-08-01") -> str:
    head = (
        "**Status: archived.** This is a record of a past position, not an\n"
        "instruction."
    )
    if replaced_by != "none":
        head += f" The current ruling is {replaced_by}."
    return record(
        rid=rid, status="archived", first_line=head,
        replaced_by=replaced_by, last_verified=last_verified,
    )


@pytest.fixture(scope="module")
def built_corpus(tmp_path_factory, empty_git_template) -> Path:
    """The committed corpus, built once for the module; `corpus` copies it."""
    root = tmp_path_factory.mktemp("authoring-corpus") / "corpus"
    (root / "docs" / "decisions").mkdir(parents=True)
    (root / "docs" / "archive").mkdir(parents=True)
    write(root, "docs/decisions/D-90-test.md", record())
    write(
        root, "docs/decisions/D-91-dependent.md",
        record(
            rid="D-91", depends_on="D-90", ruling="Depends on D-90.",
            tail="\n## Why\n\nBecause D-90 says so.\n",
        ),
    )
    with pytest.MonkeyPatch.context() as mp:
        isolate(mp, root.parent, empty_git_template)
        for args in (
            ["init", "-q", "-b", "master"], ["add", "-A"],
            ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "seed"],
        ):
            subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    return root


@pytest.fixture()
def corpus(tmp_path: Path, monkeypatch, built_corpus) -> Path:
    """D-90 in force, D-91 depending on it. Committed."""
    shutil.copytree(built_corpus, tmp_path, dirs_exist_ok=True)
    monkeypatch.setattr(a, "ROOT", tmp_path)
    monkeypatch.setattr(a, "TODAY", TODAY)
    return tmp_path


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def git(root: Path, *args: str) -> str:
    out = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=True,
    )
    return out.stdout.strip()


def isolation(root: Path) -> tuple[str, str]:
    """(HEAD, staged paths). Both must be unchanged by every verb."""
    return git(root, "rev-parse", "HEAD"), git(root, "diff", "--cached", "--name-only")


def read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def fm(root: Path, rel: str) -> dict:
    parsed, _ = parse_frontmatter(read(root, rel))
    return parsed or {}


# --- propose_record (SPEC-1 8.4) ---------------------------------------

def test_propose_record_adds_a_record(corpus):
    before = isolation(corpus)
    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)
    assert out["kind"] == "applied", out
    assert fm(corpus, "docs/decisions/D-92-new.md")["id"] == "D-92"
    assert isolation(corpus) == before, "a verb touched git"


def test_propose_record_refuses_an_id_in_force(corpus):
    out = a.propose_record("docs/decisions/D-90-again.md", record(rid="D-90"), S)
    assert out["kind"] == "error"
    assert "D-90-test.md" in out["message"]
    assert not (corpus / "docs/decisions/D-90-again.md").exists()


def test_propose_record_refuses_an_id_held_by_an_archived_file(corpus):
    """C1 sees in-force duplicates only. The verb tests the wider rule:
    at most one file holds a given id, and an id is never reused."""
    write(corpus, "docs/archive/D-70-old.md", archived_text("D-70"))
    out = a.propose_record("docs/decisions/D-70-again.md", record(rid="D-70"), S)
    assert out["kind"] == "error"
    assert "never reused" in out["message"]


def test_propose_record_rejects_an_invalid_record(corpus):
    bad = record(rid="D-92", first_line="## Ruling")  # C3
    out = a.propose_record("docs/decisions/D-92-new.md", bad, S)
    assert out["kind"] == "rejected"
    assert any(f.startswith("C3") for f in out["failures"])
    assert not (corpus / "docs/decisions/D-92-new.md").exists()


def test_propose_record_refuses_a_path_a_decodable_file_holds(corpus):
    # mcp-servers-03: the verb refused a held id and never a held path, so
    # a second proposal at the path of an uncommitted first one replaced
    # it, and the text existed nowhere. SPEC-1 8.4 only ever creates a new
    # file: a path a decodable file holds is refused, naming the file.
    path = "docs/decisions/D-92-new.md"
    first = a.propose_record(path, record(rid="D-92"), S)
    assert first["kind"] == "applied", first
    before = blobs(corpus)

    second = a.propose_record(path, record(rid="D-93"), S)
    assert second["kind"] == "error", second
    assert path in second["message"]
    assert blobs(corpus) == before, "a refused proposal moved a byte"
    assert fm(corpus, path)["id"] == "D-92"

    committed = a.propose_record("docs/decisions/D-90-test.md", record(rid="D-93"), S)
    assert committed["kind"] == "error", committed
    assert "docs/decisions/D-90-test.md" in committed["message"]
    assert blobs(corpus) == before


# --- propose_record: ids other branches hold (SPEC-3 section 6) ---------
#
# Two lines of work that each take the next free id collide when they
# merge (RadialRig issue #72). The verb reads every local and
# remote-tracking branch, as the last fetch left them, and refuses an id a
# governed file holds on any of them.

def on_branch(root: Path, branch: str, files: dict[str, str]) -> None:
    """Commit `files` on a new branch cut from master, then return to
    master, so the working tree no longer holds them."""
    git(root, "switch", "-q", "-c", branch)
    for rel, text in files.items():
        write(root, rel, text)
    git(root, "add", "-A")
    git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", branch)
    git(root, "switch", "-q", "master")


@pytest.mark.parametrize("rel, text", [
    ("docs/decisions/D-92-lane.md", record(rid="D-92")),
    ("docs/decisions/lane/D-92-lane.md", record(rid="D-92")),
    ("docs/archive/D-92-old.md", archived_text("D-92")),
    ("docs/decisions/D-92-quoted.md", record(rid="D-92").replace("id: D-92", 'id: "D-92"')),
    # parse_frontmatter strips every surrounding quote, so the search must too
    ("docs/decisions/D-92-quoted2.md", record(rid="D-92").replace("id: D-92", 'id: ""D-92""')),
    # ... and any whitespace str.strip() knows, a no-break space included
    ("docs/decisions/D-92-nbsp.md", record(rid="D-92").replace("id: D-92", "id: D-92 ")),
], ids=["in-force", "area-subfolder", "archived", "quoted-id", "quoted-twice", "no-break-space"])
def test_propose_record_refuses_an_id_another_branch_holds(corpus, rel, text):
    on_branch(corpus, "lane-a", {rel: text})
    before = isolation(corpus)
    files = blobs(corpus)

    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)

    assert out["kind"] == "error", out
    assert "lane-a" in out["message"] and rel in out["message"]
    assert "never reused" in out["message"]
    assert blobs(corpus) == files, "a refused proposal moved a byte"
    assert isolation(corpus) == before, "a verb touched git"
    assert git(corpus, "branch", "--show-current") == "master"


def test_propose_record_refuses_an_id_a_remote_tracking_branch_holds(corpus):
    """A branch another clone pushed is seen through its remote-tracking
    ref, as the last fetch left it."""
    on_branch(corpus, "lane-b", {"docs/plans/PLAN-0007-lane.md": record(rid="PLAN-0007")})
    git(corpus, "update-ref", "refs/remotes/origin/lane-b", "lane-b")
    git(corpus, "branch", "-q", "-D", "lane-b")
    # origin/HEAD only names another branch; the refusal names that branch.
    git(corpus, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/lane-b")

    out = a.propose_record("docs/plans/PLAN-0007-new.md", record(rid="PLAN-0007"), S)

    assert out["kind"] == "error", out
    assert "origin/lane-b" in out["message"]
    assert "origin/HEAD" not in out["message"]
    assert "docs/plans/PLAN-0007-lane.md" in out["message"]


def test_propose_record_reads_markdown_a_repository_marks_binary(corpus):
    """A `binary` attribute changes how git shows a file, not whether the
    validator reads it as a record."""
    write(corpus, ".gitattributes", "*.md binary\n")
    git(corpus, "add", ".gitattributes")
    git(corpus, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "attrs")
    on_branch(corpus, "lane-a", {"docs/decisions/D-92-lane.md": record(rid="D-92")})
    assert (corpus / ".gitattributes").is_file()

    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)

    assert out["kind"] == "error", out
    assert "docs/decisions/D-92-lane.md" in out["message"]


def test_propose_record_reads_record_files_the_way_the_validator_does(corpus):
    """The validator collects `*.md` without regard to case on Windows and
    with it on Linux, so a `.MD` record counts on Windows only."""
    on_branch(corpus, "lane-a", {"docs/decisions/D-92-held.MD": record(rid="D-92")})

    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)

    if os.name == "nt":
        assert out["kind"] == "error", out
        assert "D-92-held.MD" in out["message"]
    else:
        assert out["kind"] == "applied", out


def test_a_committed_record_whose_bytes_broke_is_repaired_at_its_own_path(corpus):
    """The repair above, on a record git already holds. Every branch
    carries that record at the very path being written: the same file,
    not a second holder of the id (2026-11-01 review)."""
    git(corpus, "branch", "lane-a")
    rel = "docs/decisions/D-90-test.md"
    (corpus / rel).write_bytes(record().replace("Test.", "Café.").encode("cp1252"))

    out = a.propose_record(rel, record(), S)

    assert out["kind"] == "applied", out
    assert fm(corpus, rel)["id"] == "D-90"


def test_branch_batches_keep_each_command_line_short():
    """Ref names vary in length, so batches are bounded by characters,
    not by count. A name longer than the budget goes alone."""
    refs = [f"refs/heads/{'x' * n}" for n in (10, 700, 700, 5, 3000, 1)]
    batches = a._ref_batches(refs, 1000)
    assert [r for batch in batches for r in batch] == refs
    for batch in batches:
        assert len(batch) == 1 or sum(len(r) + 1 for r in batch) <= 1000


def test_propose_record_reads_every_batch_of_branches(corpus, monkeypatch):
    """Branches are searched in batches to keep each command line short;
    an id on a branch past the first batch is still found."""
    monkeypatch.setattr(a, "REF_CHARS_PER_GREP", 1, raising=False)
    on_branch(corpus, "lane-a", {"docs/decisions/D-95-a.md": record(rid="D-95")})
    on_branch(corpus, "lane-z", {"docs/decisions/D-92-z.md": record(rid="D-92")})

    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)

    assert out["kind"] == "error", out
    assert "lane-z" in out["message"]


def test_propose_record_answers_an_id_git_cannot_take(corpus):
    """A NUL in an id cannot reach a command line. The verb says so in its
    own words rather than raising out of the tool."""
    files = blobs(corpus)
    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-9\x002"), S)
    assert out["kind"] == "error", out
    assert blobs(corpus) == files


def test_propose_record_reads_only_the_id_in_frontmatter_on_other_branches(corpus):
    """A body line that happens to read `id: D-92`, such as a fenced
    example, holds no id."""
    example = record(
        rid="D-95",
        tail="\n## Example\n\n```\n---\nid: D-92\n---\n```\n",
    )
    on_branch(corpus, "lane-a", {"docs/decisions/D-95-example.md": example})

    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)
    assert out["kind"] == "applied", out


def test_propose_record_ignores_files_outside_the_governed_layout_on_other_branches(corpus):
    """A file the validator never reads, such as working notes or a
    template, holds no id, here or on another branch."""
    on_branch(corpus, "lane-a", {
        "docs/planning/D-92-notes.md": record(rid="D-92"),
        "docs/templates/decision.md": record(rid="D-92"),
    })

    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)
    assert out["kind"] == "applied", out


def test_propose_record_reads_branches_only(corpus):
    """Tags and the snapshot refs some tools keep under refs/ are not
    lines of work, so an id they alone hold is free."""
    on_branch(corpus, "snap", {"docs/decisions/D-92-snap.md": record(rid="D-92")})
    git(corpus, "update-ref", "refs/t3/checkpoints/one", "snap")
    git(corpus, "tag", "v0", "snap")
    git(corpus, "branch", "-q", "-D", "snap")

    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)
    assert out["kind"] == "applied", out


def test_propose_record_reads_other_branches_within_its_own_corpus(tmp_path, monkeypatch):
    """A corpus below the repository root reads its own folder on each
    branch. A record under another folder belongs to another corpus. A
    person's git config does not move the paths or wrap them in color."""
    proj = tmp_path / "apps" / "web"
    write(proj, "docs/decisions/D-90-test.md", record())
    for args in (
        ["init", "-q", "-b", "master"], ["add", "-A"],
        ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "seed"],
    ):
        git(tmp_path, *args)
    on_branch(tmp_path, "lane-a", {
        "apps/web/docs/decisions/D-92-lane.md": record(rid="D-92"),
        "docs/decisions/D-93-elsewhere.md": record(rid="D-93"),
    })
    git(tmp_path, "config", "grep.fullName", "true")
    git(tmp_path, "config", "color.grep", "always")
    monkeypatch.setattr(a, "ROOT", proj)
    monkeypatch.setattr(a, "TODAY", TODAY)

    held = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)
    assert held["kind"] == "error", held
    assert "docs/decisions/D-92-lane.md" in held["message"]

    free = a.propose_record("docs/decisions/D-93-new.md", record(rid="D-93"), S)
    assert free["kind"] == "applied", free


@pytest.mark.parametrize("step", ["for-each-ref", "grep", "show"])
def test_propose_record_writes_nothing_when_other_branches_cannot_be_read(
    corpus, monkeypatch, step,
):
    """A search that fails is not a search that found nothing, at any of
    its three steps: listing the branches, searching them, reading a hit."""
    on_branch(corpus, "lane-a", {"docs/decisions/D-92-lane.md": record(rid="D-92")})
    real = a._git_run

    def failing(*args):
        if step in args:
            return subprocess.CompletedProcess(["git", *args], 128, b"", b"fatal: boom")
        return real(*args)

    monkeypatch.setattr(a, "_git_run", failing)
    files = blobs(corpus)

    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)

    assert out["kind"] == "error", out
    assert "boom" in out["message"]
    assert blobs(corpus) == files


# --- amend_ruling, position mode (SPEC-1 8.1) --------------------------

ARCHIVE_REL = "docs/archive/D-90-history-2026-08.md"


def dep_entry(last_verified: str = "2026-08-14", why: str = "Because D-90 says so.") -> dict:
    """D-91 read under 8.5, its ruling untouched. Every amend of D-90 needs
    one of these now: the verb walks the chain and refuses without it."""
    return {
        "path": DEP,
        "text": record(
            rid="D-91", depends_on="D-90", last_verified=last_verified,
            ruling="Depends on D-90.", tail=f"\n## Why\n\n{why}\n",
        ),
    }


def amend_position(corpus, **kw):
    kw.setdefault("propagate", [dep_entry()])
    kw.setdefault("summary", S)
    return a.amend_ruling(
        id="D-90",
        mode="position",
        text=record(ruling="The ruling changed."),
        archive={
            "path": ARCHIVE_REL,
            "text": archived_text("D-90-history-2026-08", replaced_by="D-90"),
        },
        **kw,
    )


def test_a_second_amendment_in_one_month_never_overwrites_the_first(corpus):
    # mcp-servers-01: SPEC-1 8.1 names one archive path per record and
    # month, and the second amendment used to land on it silently. Now
    # the verb refuses before any write and names the next free path.
    first = amend_position(corpus)
    assert first["kind"] == "applied", first
    entry = (corpus / ARCHIVE_REL).read_bytes()
    live = read(corpus, "docs/decisions/D-90-test.md")

    def again(path: str, ruling: str) -> dict:
        return a.amend_ruling(
            id="D-90", mode="position", text=record(ruling=ruling),
            archive={"path": path, "text": archived_text("D-90-history-2026-08-b", replaced_by="D-90")},
            propagate=[dep_entry("2026-08-15")], summary=S,
        )

    second = again(ARCHIVE_REL, "Changed again.")
    assert second["kind"] == "error", second
    assert "docs/archive/D-90-history-2026-08-b.md" in second["message"]
    assert (corpus / ARCHIVE_REL).read_bytes() == entry, "the first entry was overwritten"
    assert read(corpus, "docs/decisions/D-90-test.md") == live
    assert "Changed again." not in live

    third = again("docs/archive/D-90-history-2026-08-b.md", "Changed again.")
    assert third["kind"] == "applied", third
    assert (corpus / ARCHIVE_REL).read_bytes() == entry
    assert (corpus / "docs/archive/D-90-history-2026-08-b.md").is_file()

    fourth = again("docs/archive/D-90-history-2026-08-b.md", "And again.")
    assert fourth["kind"] == "error", fourth
    assert "docs/archive/D-90-history-2026-08-c.md" in fourth["message"]


def test_an_amendment_that_changes_the_id_is_refused_before_any_write(corpus):
    # mcp-servers-04: the verb resolved the record by id and wrote the
    # caller's text over it without comparing ids, so an uncommitted
    # record could be amended to a new id, leaving the archive entry's
    # replaced-by pointing at an id no file held. C5 saw only committed
    # paths. Both modes now refuse a mismatch first, naming both ids.
    path = "docs/decisions/D-92-new.md"
    assert a.propose_record(path, record(rid="D-92"), S)["kind"] == "applied"
    before = blobs(corpus)

    position = a.amend_ruling(
        id="D-92", mode="position", text=record(rid="D-99", ruling="Renamed."),
        archive={
            "path": "docs/archive/D-92-history-2026-08.md",
            "text": archived_text("D-92-history-2026-08", replaced_by="D-92"),
        },
        summary=S,
    )
    assert position["kind"] == "error", position
    assert "D-92" in position["message"] and "D-99" in position["message"]
    assert blobs(corpus) == before, "a refused amendment moved a byte"
    assert not (corpus / "docs/archive/D-92-history-2026-08.md").exists()

    metadata = a.amend_ruling(
        id="D-90", mode="metadata", text=record(rid="D-99", last_verified="2026-08-15"),
        summary=S,
    )
    assert metadata["kind"] == "error", metadata
    assert "D-90" in metadata["message"] and "D-99" in metadata["message"]
    assert blobs(corpus) == before


BAD = "docs/decisions/D-93-bad.md"
BAD_LINE = f"C2 (metadata) {BAD}: file is not valid UTF-8"


def seed_bad(corpus) -> bytes:
    raw = record(rid="D-93").replace("Test.", "Caf\u00e9 said \u201cno\u201d.").encode("cp1252")
    (corpus / BAD).write_bytes(raw)
    return raw


def test_a_file_that_is_not_utf8_is_inherited_and_a_write_at_its_path_repairs_it(corpus):
    # docs-engine-01: every verb used to raise while one cp1252 file stood
    # in the corpus. A change beside it applies and inherits the C2 line;
    # a propose_record at its path replaces the bytes and the line is gone.
    raw = seed_bad(corpus)
    beside = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)
    assert beside["kind"] == "applied", beside
    assert BAD_LINE in beside["inherited"]
    assert (corpus / BAD).read_bytes() == raw

    repair = a.propose_record(BAD, record(rid="D-93"), S)
    assert repair["kind"] == "applied", repair
    assert BAD_LINE not in repair["inherited"]
    assert fm(corpus, BAD)["id"] == "D-93"
    assert v.validate(corpus, today=TODAY, baseline={}) == []


def test_amend_and_retire_cannot_reach_a_file_that_is_not_utf8(corpus):
    # docs-engine-01: the loader skips the file, so neither verb finds its
    # id; the existing refusal answers, and nothing raises.
    seed_bad(corpus)
    amend = a.amend_ruling(id="D-93", mode="metadata", text=record(rid="D-93"), summary=S)
    assert amend == {"kind": "error", "message": "no in-force record holds id 'D-93'"}
    retire = a.retire_ruling(id="D-93", text=archived_text("D-93"), summary=S)
    assert retire == {"kind": "error", "message": "no in-force record holds id 'D-93'"}


def test_a_propagate_entry_naming_a_file_that_is_not_utf8_does_not_raise(corpus):
    # docs-engine-01: the propagate read decodes the standing file to
    # compare what it rules. A file that does not decode is refused by
    # name, and the amendment writes nothing.
    raw = seed_bad(corpus)
    live = read(corpus, "docs/decisions/D-90-test.md")
    out = amend_position(
        corpus, propagate=[dep_entry(), {"path": BAD, "text": record(rid="D-93")}],
    )
    assert out["kind"] == "error", out
    assert BAD in out["message"] and "not valid UTF-8" in out["message"]
    assert read(corpus, "docs/decisions/D-90-test.md") == live
    assert not (corpus / ARCHIVE_REL).exists()
    assert (corpus / BAD).read_bytes() == raw


def test_amend_position_writes_both_files(corpus):
    before = isolation(corpus)
    out = amend_position(corpus)
    assert out["kind"] == "applied", out
    assert "The ruling changed." in read(corpus, "docs/decisions/D-90-test.md")
    assert (corpus / ARCHIVE_REL).is_file()
    assert isolation(corpus) == before


def test_the_verb_writes_the_archive_entry_last_verified(corpus):
    """D-18 constraint 9. The value is carried from the record being
    archived as git HEAD holds it, never the archival date and never the
    caller's. The setup commits, because HEAD is now the source (G18)."""
    write(corpus, "docs/decisions/D-90-test.md", record(last_verified="2026-06-15"))
    git(corpus, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "recheck")
    out = a.amend_ruling(
        id="D-90",
        mode="position",
        text=record(ruling="New.", last_verified="2026-08-01"),
        summary=S,
        archive={
            "path": ARCHIVE_REL,
            "text": archived_text(
                "D-90-history-2026-08", replaced_by="D-90", last_verified="2026-08-01",
            ),
        },
        propagate=[dep_entry()],
    )
    assert out["kind"] == "applied", out
    assert fm(corpus, ARCHIVE_REL)["last-verified"] == "2026-06-15"


def test_a_propagation_stamp_does_not_reach_the_archive_entry(corpus):
    """G18. An 8.5 stamp moves the live date to today. A later 8.1 on that
    same record must not archive the stamped value: the position it retires
    was last really checked on the committed date, and constraint 9 asks
    for that one. The stamp and the amend are two calls, so no single-call
    check can see the pair; the entry is dated from git HEAD instead."""
    stamped = record(
        rid="D-91", depends_on="D-90", last_verified="2026-08-15",
        ruling="Depends on D-90.", tail="\n## Why\n\nBecause D-90 says so.\n",
    )
    first = amend_position(corpus, propagate=[{"path": DEP, "text": stamped}])
    assert first["kind"] == "applied", first
    assert fm(corpus, DEP)["last-verified"] == "2026-08-15"

    dep_archive = "docs/archive/D-91-history-2026-08.md"
    second = a.amend_ruling(
        id="D-91",
        mode="position",
        text=record(
            rid="D-91", depends_on="D-90", last_verified="2026-08-15",
            ruling="D-91 now rules for itself.",
            tail="\n## Why\n\nBecause D-90 says so.\n",
        ),
        summary=S,
        archive={
            "path": dep_archive,
            "text": archived_text("D-91-history-2026-08", replaced_by="D-91"),
        },
    )
    assert second["kind"] == "applied", second
    assert fm(corpus, dep_archive)["last-verified"] == "2026-08-01"


def test_a_record_git_head_does_not_carry_falls_back_to_the_working_tree(corpus):
    """The HEAD lookup has one gap: a record proposed and amended before
    any commit. The working-tree date is then the only date there is, and
    no stamp can have moved it, because nothing depends on the record."""
    new = "docs/decisions/D-92-new.md"
    assert a.propose_record(new, record(rid="D-92", last_verified="2026-07-04"), S)[
        "kind"
    ] == "applied"
    out = a.amend_ruling(
        id="D-92",
        mode="position",
        text=record(rid="D-92", last_verified="2026-07-04", ruling="Reversed."),
        summary=S,
        archive={
            "path": "docs/archive/D-92-history-2026-08.md",
            "text": archived_text("D-92-history-2026-08", replaced_by="D-92"),
        },
    )
    assert out["kind"] == "applied", out
    assert fm(corpus, "docs/archive/D-92-history-2026-08.md")[
        "last-verified"
    ] == "2026-07-04"


def test_amend_position_needs_an_archive_entry(corpus):
    out = a.amend_ruling(id="D-90", mode="position", text=record(ruling="New."), summary=S)
    assert out["kind"] == "error"
    assert "8.1" in out["message"]


def test_amend_refuses_an_unknown_id(corpus):
    out = a.amend_ruling(id="D-99", mode="metadata", text=record(rid="D-99"), summary=S)
    assert out["kind"] == "error"
    assert "D-99" in out["message"]


def test_amend_refuses_an_archived_record(corpus):
    """A record that has left cannot be amended back into force."""
    write(corpus, "docs/archive/D-70-old.md", archived_text("D-70"))
    out = a.amend_ruling(id="D-70", mode="metadata", text=archived_text("D-70"), summary=S)
    assert out["kind"] == "error"


# --- amend_ruling, metadata mode (SPEC-1 8.6) --------------------------

def test_metadata_accepts_a_last_verified_bump(corpus):
    before = isolation(corpus)
    out = a.amend_ruling(
        id="D-90", mode="metadata", text=record(last_verified="2026-08-14"), summary=S,
    )
    assert out["kind"] == "applied", out
    assert fm(corpus, "docs/decisions/D-90-test.md")["last-verified"] == "2026-08-14"
    assert isolation(corpus) == before


def test_metadata_refuses_a_body_change(corpus):
    """The mode that archives nothing cannot carry a position change
    through it. This is D1, made structurally impossible."""
    original = read(corpus, "docs/decisions/D-90-test.md")
    out = a.amend_ruling(
        id="D-90", mode="metadata",
        text=record(last_verified="2026-08-14", ruling="Quietly reversed."),
        summary=S,
    )
    assert out["kind"] == "error"
    assert "position mode" in out["message"]
    assert read(corpus, "docs/decisions/D-90-test.md") == original


def test_metadata_refuses_a_grade_change(corpus):
    """A re-check records evidence and never moves a grade (D-19)."""
    out = a.amend_ruling(
        id="D-90", mode="metadata",
        text=record(last_verified="2026-08-14", grade="verified"),
        summary=S,
    )
    assert out["kind"] == "error"


def test_metadata_refuses_to_archive_or_propagate(corpus):
    out = a.amend_ruling(
        id="D-90", mode="metadata", text=record(last_verified="2026-08-14"),
        summary=S, archive={"path": ARCHIVE_REL, "text": archived_text("x")},
    )
    assert out["kind"] == "error"
    assert "8.6" in out["message"]


# --- Propagation (SPEC-1 8.5, D-18 constraint 8) -----------------------

DEP = "docs/decisions/D-91-dependent.md"


def test_propagation_may_edit_text_outside_the_ruling(corpus):
    out = amend_position(corpus, propagate=[{
        "path": DEP,
        "text": record(
            rid="D-91", depends_on="D-90", last_verified="2026-08-14",
            ruling="Depends on D-90.",
            tail="\n## Why\n\nBecause D-90 says so, as amended today.\n",
        ),
    }])
    assert out["kind"] == "applied", out
    assert fm(corpus, DEP)["last-verified"] == "2026-08-14"
    assert "as amended today" in read(corpus, DEP)


def test_propagation_may_bump_the_date_alone(corpus):
    """8.5 stamps last-verified on every record read, whether or not its
    text changed, so the review leaves a mark."""
    out = amend_position(corpus, propagate=[{
        "path": DEP,
        "text": record(
            rid="D-91", depends_on="D-90", last_verified="2026-08-14",
            ruling="Depends on D-90.", tail="\n## Why\n\nBecause D-90 says so.\n",
        ),
    }])
    assert out["kind"] == "applied", out
    assert fm(corpus, DEP)["last-verified"] == "2026-08-14"


def test_propagation_without_a_stamp_is_refused(corpus):
    """Review finding 2026-08-16: a propagate entry byte-identical to
    disk was accepted, so 8.5's set was enforced but not its mark. The
    stamp is the mark of the read; an entry that does not move
    last-verified is refused."""
    original = read(corpus, DEP)
    out = amend_position(corpus, propagate=[{"path": DEP, "text": original}])
    assert out["kind"] == "error"
    assert "last-verified" in out["message"]
    assert read(corpus, DEP) == original


def test_propagation_accepts_a_date_already_at_today(corpus):
    """Finding 2026-08-18 (amending D-35 with D-36 landed the same day):
    a dependent verified today already carries the stamp 8.5 would leave,
    so no entry can move its date. The mark check accepts a date equal to
    today, while _missing_propagation still requires the entry; without
    this the two checks deadlock and force a direct-edit fallback."""
    today = TODAY.isoformat()
    stamped = record(
        rid="D-91", depends_on="D-90", last_verified=today,
        ruling="Depends on D-90.", tail="\n## Why\n\nBecause D-90 says so.\n",
    )
    write(corpus, DEP, stamped)
    out = amend_position(corpus, propagate=[{"path": DEP, "text": stamped}])
    assert out["kind"] == "applied", out
    assert fm(corpus, DEP)["last-verified"] == today


def test_no_verb_reads_the_wall_clock(corpus, monkeypatch):
    # tests-01: the verbs used to land with the real date, so every fixture
    # date here went stale on a calendar day. With the seam pinned, a wall
    # clock a year on changes nothing; cleared, the seam reads the clock at
    # the call, so it was never frozen at import.
    class _Day(dt.date):
        @classmethod
        def today(cls):
            return dt.date(2027, 6, 1)

    monkeypatch.setattr(txn.dt, "date", _Day)
    monkeypatch.setattr(a.dt, "date", _Day)
    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)
    assert out["kind"] == "applied", out
    out = amend_position(corpus)
    assert out["kind"] == "applied", out

    monkeypatch.setattr(a, "TODAY", None)
    late = a.propose_record("docs/decisions/D-93-late.md", record(rid="D-93"), S)
    assert late["kind"] == "rejected", late
    assert any(f.startswith("C6 (freshness)") for f in late["failures"]), late


def test_propagation_may_not_reword_a_ruling_even_harmlessly(corpus):
    """The boundary is the section, not the meaning. No check can tell a
    reword from a reversal inside `## Ruling`, so propagation may not
    enter it at all. A genuine reword takes its own 8.1 amendment."""
    out = amend_position(corpus, propagate=[{
        "path": DEP,
        "text": record(
            rid="D-91", depends_on="D-90", last_verified="2026-08-14",
            ruling="Depends upon D-90.",  # one word, same meaning
            tail="\n## Why\n\nBecause D-90 says so.\n",
        ),
    }])
    assert out["kind"] == "error"
    assert "wording only" in out["message"]


def test_the_verb_identifies_a_dependent_the_caller_left_out(corpus):
    """Research control 4: a changed decision identifies and updates its
    dependents in the same reviewed change. The caller declares nothing
    here, and the verb finds D-91 on its own."""
    out = amend_position(corpus, propagate=[])
    assert out["kind"] == "error"
    assert DEP in out["message"]
    assert "8.5" in out["message"]
    assert not (corpus / ARCHIVE_REL).exists()


def test_the_chain_is_transitive(corpus):
    """G7: propagation reads the whole chain, direct and transitive. D-94
    depends on D-91, which depends on D-90."""
    write(
        corpus, "docs/decisions/D-94-far.md",
        record(rid="D-94", depends_on="D-91", ruling="Depends on D-91."),
    )
    out = amend_position(corpus)  # declares D-91 only
    assert out["kind"] == "error"
    assert "D-94-far.md" in out["message"]


def test_a_record_with_no_dependents_needs_no_propagation(corpus):
    out = a.amend_ruling(
        id="D-91", mode="position",
        text=record(rid="D-91", depends_on="D-90", ruling="Changed."),
        summary=S,
        archive={
            "path": "docs/archive/D-91-history-2026-08.md",
            "text": archived_text("D-91-history-2026-08", replaced_by="D-91"),
        },
    )
    assert out["kind"] == "applied", out


def test_metadata_mode_needs_no_propagation(corpus):
    """8.6 changes no position, so nothing propagates and the chain is
    not walked."""
    out = a.amend_ruling(
        id="D-90", mode="metadata", text=record(last_verified="2026-08-14"), summary=S,
    )
    assert out["kind"] == "applied", out


def test_propagation_refuses_to_change_what_a_dependent_rules(corpus):
    """The defect Phase 1 run 2 left standing: an 8.5 edit rewrote a
    dependent's ruling and archived nothing."""
    original = read(corpus, DEP)
    out = amend_position(corpus, propagate=[{
        "path": DEP,
        "text": record(
            rid="D-91", depends_on="D-90", ruling="Now rules something else.",
            tail="\n## Why\n\nBecause D-90 says so.\n",
        ),
    }])
    assert out["kind"] == "error"
    assert DEP in out["message"]
    assert "position mode" in out["message"]
    assert read(corpus, DEP) == original
    assert not (corpus / ARCHIVE_REL).exists(), "a rejected call wrote the archive entry"


def test_propagation_refuses_a_body_edit_where_there_is_no_ruling_section(corpus):
    write(
        corpus, "docs/decisions/D-93-plain.md",
        "---\nid: D-93\ntitle: Plain\ntype: decision\nstatus: in-force\n"
        "grade: decided\nowner: tester\nscope: test scope\neffective: 2026-08-01\n"
        "last-verified: 2026-08-01\nsupersedes: none\nreplaced-by: none\n---\n\n"
        "**Status: in-force.**\n\nNo ruling heading here.\n",
    )
    out = amend_position(corpus, propagate=[dep_entry(), {
        "path": "docs/decisions/D-93-plain.md",
        "text": "---\nid: D-93\ntitle: Plain\ntype: decision\nstatus: in-force\n"
                "grade: decided\nowner: tester\nscope: test scope\n"
                "effective: 2026-08-01\nlast-verified: 2026-08-14\n"
                "supersedes: none\nreplaced-by: none\n---\n\n"
                "**Status: in-force.**\n\nRewritten body.\n",
    }])
    assert out["kind"] == "error"
    assert "no '## Ruling' section" in out["message"]


# --- The unchanged list (SPEC-3 section 4.3, PLAN-0026 phase 3) --------

def stamp(raw: bytes, was: str = "2026-08-01") -> bytes:
    """`raw` with its one last-verified line moved to TODAY, nothing else."""
    old, new = f"last-verified: {was}".encode(), f"last-verified: {TODAY.isoformat()}".encode()
    assert raw.count(old) == 1, "the fixture must hold the line once"
    return raw.replace(old, new)


def amend_with(unchanged, propagate=None):
    return a.amend_ruling(
        id="D-90", mode="position", text=record(ruling="The ruling changed."),
        summary=S,
        archive={
            "path": ARCHIVE_REL,
            "text": archived_text("D-90-history-2026-08", replaced_by="D-90"),
        },
        propagate=propagate, unchanged=unchanged,
    )


def retire_with(unchanged, propagate=None):
    return a.retire_ruling(
        id="D-90", text=archived_text("D-90"), summary=S,
        propagate=propagate, unchanged=unchanged,
    )


CALLS = {"amend_ruling": amend_with, "retire_ruling": retire_with}


@pytest.mark.parametrize("verb", sorted(CALLS))
def test_a_dependent_named_unchanged_gets_todays_date_and_nothing_else(corpus, verb):
    """PLAN-0026 phase 3: the caller names, by path alone, a dependent it
    read and left as it is, and the verb moves that file's last-verified
    line to the review date. No other byte of the file moves."""
    before = isolation(corpus)
    raw = (corpus / DEP).read_bytes()
    out = CALLS[verb]([DEP])
    assert out["kind"] == "applied", out
    assert DEP in out["paths"]
    assert (corpus / DEP).read_bytes() == stamp(raw)
    assert isolation(corpus) == before


def test_the_stamp_keeps_windows_line_endings(corpus):
    """A working tree under core.autocrlf holds docs with CRLF endings, as
    this repository's does on Windows. The verb replaces the one line on
    the file's own bytes; it never writes back a normalized copy
    (BUG-0011)."""
    crlf = read(corpus, DEP).replace("\n", "\r\n").encode("utf-8")
    (corpus / DEP).write_bytes(crlf)
    out = amend_with([DEP])
    assert out["kind"] == "applied", out
    assert (corpus / DEP).read_bytes() == stamp(crlf)


def test_a_dependent_already_dated_today_is_left_alone(corpus):
    """SPEC-3 section 4.3: a file already dated today carries the mark
    this review would leave, so the verb does not write it."""
    write(corpus, DEP, record(
        rid="D-91", depends_on="D-90", last_verified=TODAY.isoformat(),
        ruling="Depends on D-90.", tail="\n## Why\n\nBecause D-90 says so.\n",
    ))
    raw = (corpus / DEP).read_bytes()
    out = amend_with([DEP])
    assert out["kind"] == "applied", out
    assert DEP not in out["paths"]
    assert (corpus / DEP).read_bytes() == raw


def test_a_path_named_twice_is_stamped_once(corpus):
    raw = (corpus / DEP).read_bytes()
    out = amend_with([DEP, DEP])
    assert out["kind"] == "applied", out
    assert out["paths"].count(DEP) == 1
    assert (corpus / DEP).read_bytes() == stamp(raw)


def test_the_two_lists_together_cover_the_chain(corpus):
    """Part of a chain may come back as text and the rest by name; a
    dependent in neither list is refused by name, as it always was."""
    far = "docs/decisions/D-94-far.md"
    write(corpus, far, record(rid="D-94", depends_on="D-91", ruling="Depends on D-91."))
    before = blobs(corpus)
    missed = amend_with([], propagate=[dep_entry()])
    assert missed["kind"] == "error", missed
    assert far in missed["message"]
    assert blobs(corpus) == before

    out = amend_with([far], propagate=[dep_entry()])
    assert out["kind"] == "applied", out
    assert fm(corpus, far)["last-verified"] == TODAY.isoformat()
    assert fm(corpus, DEP)["last-verified"] == "2026-08-14"


@pytest.mark.parametrize("stray", ["another record", "the record itself", "no file", "not UTF-8"])
@pytest.mark.parametrize("verb", sorted(CALLS))
def test_an_unchanged_path_outside_the_chain_is_refused_by_name(corpus, verb, stray):
    path = {
        "another record": "docs/decisions/D-92-other.md",
        "the record itself": "docs/decisions/D-90-test.md",
        "no file": "docs/decisions/D-99-nowhere.md",
        "not UTF-8": BAD,
    }[stray]
    if stray == "another record":
        write(corpus, path, record(rid="D-92"))
    if stray == "not UTF-8":
        seed_bad(corpus)
    before = blobs(corpus)
    out = CALLS[verb]([DEP, path])
    assert out["kind"] == "error", out
    assert path in out["message"] and "chain" in out["message"]
    assert blobs(corpus) == before


@pytest.mark.parametrize("verb", sorted(CALLS))
def test_a_path_in_both_lists_is_refused_by_name(corpus, verb):
    before = blobs(corpus)
    out = CALLS[verb]([DEP], propagate=[dep_entry()])
    assert out["kind"] == "error", out
    assert DEP in out["message"] and "propagate" in out["message"]
    assert blobs(corpus) == before


@pytest.mark.parametrize("verb", sorted(CALLS))
def test_a_dependent_with_no_last_verified_line_is_refused_by_name(corpus, verb):
    """The verb adds no field (SPEC-3 section 4.3). A line that looks like
    the field but sits in the body is not the field, and stays as it is."""
    bare = record(
        rid="D-91", depends_on="D-90", ruling="Depends on D-90.",
        tail="\n## Why\n\nlast-verified: 2020-01-01\n",
    ).replace("last-verified: 2026-08-01\n", "", 1)
    write(corpus, DEP, bare)
    before = blobs(corpus)
    out = CALLS[verb]([DEP])
    assert out["kind"] == "error", out
    assert DEP in out["message"] and "last-verified" in out["message"]
    assert "chain" not in out["message"]
    assert blobs(corpus) == before


def test_metadata_mode_takes_no_unchanged_list(corpus):
    """8.6 propagates nothing, so it stamps nothing either."""
    before = blobs(corpus)
    out = a.amend_ruling(
        id="D-90", mode="metadata", text=record(last_verified="2026-08-14"),
        summary=S, unchanged=[DEP],
    )
    assert out["kind"] == "error", out
    assert "8.6" in out["message"]
    assert blobs(corpus) == before


# --- retire_ruling (SPEC-1 8.2 and 8.3) --------------------------------

def test_retire_without_a_successor(corpus):
    before = isolation(corpus)
    out = a.retire_ruling(
        id="D-90", text=archived_text("D-90"), summary=S, propagate=[dep_entry()],
    )
    assert out["kind"] == "applied", out
    assert not (corpus / "docs/decisions/D-90-test.md").exists()
    assert fm(corpus, "docs/archive/D-90-test.md")["status"] == "archived"
    assert isolation(corpus) == before


def test_retire_with_a_successor_lands_both(corpus):
    before = isolation(corpus)
    out = a.retire_ruling(
        id="D-90",
        text=archived_text("D-90", replaced_by="D-92"),
        summary=S,
        successor={
            "path": "docs/decisions/D-92-successor.md",
            "text": record(rid="D-92", ruling="The successor rules."),
        },
        propagate=[dep_entry()],
    )
    assert out["kind"] == "applied", out
    assert not (corpus / "docs/decisions/D-90-test.md").exists()
    assert fm(corpus, "docs/archive/D-90-test.md")["replaced-by"] == "D-92"
    assert fm(corpus, "docs/decisions/D-92-successor.md")["id"] == "D-92"
    assert isolation(corpus) == before


def test_a_retirement_repoints_its_history_entries_and_names_them(corpus):
    # Issue #99: a record that was ever amended has history entries whose
    # head links to its live path (SPEC-1 8.1 step 3). Retiring it broke
    # each link, the gate rejected the call, and the only way through was
    # a hand edit of the archive. The verb now lands in one call, repoints
    # the links to the archived record, and names each rewritten entry in
    # its result, so the person sees them in the diff.
    entry = "docs/archive/D-90-history-2026-07.md"
    head = "\nThis archived the position [D-90](../decisions/D-90-test.md) held.\n"
    write(corpus, entry, archived_text("D-90-history-2026-07") + head)
    git(corpus, "add", "-A")
    git(corpus, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "history")
    before = isolation(corpus)

    out = a.retire_ruling(
        id="D-90", text=archived_text("D-90"), summary=S, propagate=[dep_entry()],
    )
    assert out["kind"] == "applied", out
    assert entry in out["paths"]
    assert read(corpus, entry) == archived_text("D-90-history-2026-07") + head.replace(
        "../decisions/D-90-test.md", "D-90-test.md"
    )
    assert fm(corpus, "docs/archive/D-90-test.md")["status"] == "archived"
    assert isolation(corpus) == before


def test_a_successor_may_not_reuse_the_id(corpus):
    out = a.retire_ruling(
        id="D-90",
        text=archived_text("D-90", replaced_by="D-90"),
        summary=S,
        successor={"path": "docs/decisions/D-90-new.md", "text": record(rid="D-90")},
    )
    assert out["kind"] == "error"
    assert "8.1" in out["message"]


def test_the_retired_record_must_point_at_its_successor(corpus):
    out = a.retire_ruling(
        id="D-90",
        text=archived_text("D-90"),  # replaced-by left at none
        summary=S,
        successor={
            "path": "docs/decisions/D-92-successor.md", "text": record(rid="D-92"),
        },
    )
    assert out["kind"] == "error"
    assert "replaced-by" in out["message"]
    assert (corpus / "docs/decisions/D-90-test.md").is_file()


def test_a_retirement_that_renames_its_id_is_refused_before_any_write(corpus):
    # G17, then mcp-servers-04: C5 caught the rename only on a committed
    # path. The verb now compares the moved text's id with the id argument
    # and refuses first, naming both, whether or not HEAD carries the file.
    before = blobs(corpus)
    out = a.retire_ruling(
        id="D-90", text=archived_text("D-99"), summary=S, propagate=[dep_entry()],
    )
    assert out["kind"] == "error", out
    assert "D-90" in out["message"] and "D-99" in out["message"]
    assert blobs(corpus) == before, "a refused retirement moved a byte"

    path = "docs/decisions/D-92-new.md"
    assert a.propose_record(path, record(rid="D-92"), S)["kind"] == "applied"
    before = blobs(corpus)
    uncommitted = a.retire_ruling(id="D-92", text=archived_text("D-99"), summary=S)
    assert uncommitted["kind"] == "error", uncommitted
    assert "D-92" in uncommitted["message"] and "D-99" in uncommitted["message"]
    assert blobs(corpus) == before


def test_a_retirement_onto_a_same_named_archive_file_is_refused_with_the_direct_edit_named(corpus):
    # mcp-servers-03 (folded): SPEC-1 8.2 and 8.3 fix the destination to
    # the record's own filename, and the move wrote over an archive file
    # of that name. No -b name is open to a move that keeps its filename,
    # so the verb returns the transaction's refusal, naming the standing
    # file and the direct edit under SPEC-1 section 8.
    standing = "docs/archive/D-90-test.md"
    write(corpus, standing, archived_text("D-90").replace("Test.", "The standing entry."))
    before = blobs(corpus)

    out = a.retire_ruling(
        id="D-90", text=archived_text("D-90"), summary=S, propagate=[dep_entry()],
    )
    assert out["kind"] == "error", out
    assert standing in out["message"]
    assert "SPEC-1 section 8" in out["message"] and "direct edit" in out["message"]
    assert blobs(corpus) == before, "a refused retirement moved a byte"
    assert "The standing entry." in read(corpus, standing)
    assert (corpus / "docs/decisions/D-90-test.md").is_file()


def test_a_successor_never_lands_on_an_uncommitted_file(corpus):
    # mcp-servers-03 (folded): a retirement's successor was a plain Write,
    # so it replaced an uncommitted archive entry, or an uncommitted
    # proposal under docs/decisions/, with no git copy to restore. The
    # successor's path is refused like a proposal's when a decodable file
    # holds it, and both files of the retirement stay where they were.
    entry = "docs/archive/D-92-history-2026-07.md"
    write(corpus, entry, archived_text("D-92-history-2026-07"))
    proposal = "docs/decisions/D-92-new.md"
    assert a.propose_record(proposal, record(rid="D-92"), S)["kind"] == "applied"
    before = blobs(corpus)

    def retire(path: str, rid: str) -> dict:
        return a.retire_ruling(
            id="D-90", text=archived_text("D-90", replaced_by=rid), summary=S,
            successor={"path": path, "text": record(rid=rid, ruling="The successor rules.")},
            propagate=[dep_entry()],
        )

    archive = retire(entry, "D-93")
    assert archive["kind"] == "error", archive
    assert entry in archive["message"]
    assert blobs(corpus) == before, "a refused successor moved a byte"

    decisions = retire(proposal, "D-93")
    assert decisions["kind"] == "error", decisions
    assert proposal in decisions["message"]
    assert blobs(corpus) == before, "a refused successor moved a byte"
    assert fm(corpus, proposal)["id"] == "D-92"
    assert (corpus / "docs/decisions/D-90-test.md").is_file()


# A successor is a new record (SPEC-1 8.3 step 1), so its id takes the test
# a proposal's takes (SPEC-3 sections 5 and 6): no file here, and no
# governed file on another branch, may hold it. The 2026-11-01 review
# found the successor tested only against the id it replaces.

def retire_to(rid: str) -> dict:
    return a.retire_ruling(
        id="D-90", text=archived_text("D-90", replaced_by=rid), summary=S,
        successor={
            "path": f"docs/decisions/{rid}-successor.md",
            "text": record(rid=rid, ruling="The successor rules."),
        },
        propagate=[dep_entry()],
    )


def test_a_successor_may_not_take_an_id_an_archived_file_holds(corpus):
    write(corpus, "docs/archive/D-70-old.md", archived_text("D-70"))
    before = blobs(corpus)

    out = retire_to("D-70")

    assert out["kind"] == "error", out
    assert "docs/archive/D-70-old.md" in out["message"]
    assert blobs(corpus) == before, "a refused successor moved a byte"


def test_a_successor_may_not_take_an_id_another_branch_holds(corpus):
    on_branch(corpus, "lane-a", {"docs/decisions/D-92-lane.md": record(rid="D-92")})
    before = blobs(corpus)

    out = retire_to("D-92")

    assert out["kind"] == "error", out
    assert "lane-a" in out["message"] and "docs/decisions/D-92-lane.md" in out["message"]
    assert blobs(corpus) == before, "a refused successor moved a byte"


# --- The summary (PLAN-0012 phase 2, D-35 commitment 2) ----------------

def tool_list():
    return asyncio.run(a.build_server().list_tools())


def call(name: str, arguments: dict):
    return asyncio.run(a.build_server().call_tool(name, arguments))


def test_a_call_without_a_summary_fails_validation(corpus):
    """The field is required. A call that leaves it out never reaches the
    verb: the framework refuses it, as it refuses a missing path or text."""
    from mcp.server.mcpserver.exceptions import ToolError

    with pytest.raises(ToolError, match="summary"):
        call("propose_record", {
            "path": "docs/decisions/D-92-new.md", "text": record(rid="D-92"),
        })
    assert not (corpus / "docs/decisions/D-92-new.md").exists()


@pytest.mark.parametrize("summary", ["", "   ", "\n\t"])
def test_an_empty_summary_is_rejected(corpus, summary):
    """Present but empty is a change that does not yet pass, so it comes
    back rejected with the fix named, not as an error (SPEC-3 section 7).
    Whitespace alone is empty."""
    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), summary)
    assert out["kind"] == "rejected", out
    assert "empty" in out["reason"] and "one plain sentence" in out["reason"]
    assert out["paths"] == ["docs/decisions/D-92-new.md"]
    assert out["failures"] == []
    assert not (corpus / "docs/decisions/D-92-new.md").exists()


def test_a_summary_over_the_limit_is_rejected(corpus):
    long = "x" * (a.SUMMARY_MAX + 1)
    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), long)
    assert out["kind"] == "rejected", out
    assert str(a.SUMMARY_MAX + 1) in out["reason"] and str(a.SUMMARY_MAX) in out["reason"]
    assert not (corpus / "docs/decisions/D-92-new.md").exists()


def test_a_summary_at_the_limit_is_applied(corpus):
    """Surrounding whitespace is trimmed before the length is measured."""
    exact = "y" * a.SUMMARY_MAX
    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), f"  {exact}\n")
    assert out["kind"] == "applied", out
    assert out["summary"] == exact


def test_the_applied_result_echoes_the_summary(corpus):
    """The verb returns the sentence the agent shows the person."""
    out = a.propose_record("docs/decisions/D-92-new.md", record(rid="D-92"), S)
    assert out["kind"] == "applied", out
    assert out["summary"] == S


def test_every_verb_rejects_an_empty_summary_and_writes_nothing(corpus):
    before = {rel: read(corpus, rel) for rel in ("docs/decisions/D-90-test.md", DEP)}
    amend = amend_position(corpus, summary=" ")
    retire = a.retire_ruling(
        id="D-90", text=archived_text("D-90"), summary="", propagate=[dep_entry()],
    )
    assert amend["kind"] == "rejected" and retire["kind"] == "rejected"
    assert amend["paths"] == sorted([ARCHIVE_REL, DEP, "docs/decisions/D-90-test.md"])
    assert retire["paths"] == sorted([DEP, "docs/archive/D-90-test.md"])
    assert not (corpus / ARCHIVE_REL).exists()
    assert (corpus / "docs/decisions/D-90-test.md").is_file()
    assert {rel: read(corpus, rel) for rel in before} == before


def test_a_malformed_call_is_reported_before_its_summary(corpus):
    """A bad summary on a bad call still gets the malformation first; the
    server never converts an error into a rejection (SPEC-3 section 7)."""
    out = a.amend_ruling(id="D-99", mode="metadata", text=record(rid="D-99"), summary="")
    assert out["kind"] == "error"
    assert "D-99" in out["message"]


def test_the_summary_is_carried_by_the_schema():
    """Required on every verb, described for the model, and unbounded in
    the schema on purpose: the bound is the verb's, so an overlong
    sentence comes back rejected with the fix named."""
    for tool in tool_list():
        spec = tool.input_schema["properties"]["summary"]
        assert "summary" in tool.input_schema["required"], tool.name
        assert spec["type"] == "string" and "sentence" in spec["description"], tool.name
        assert "minLength" not in spec and "maxLength" not in spec, tool.name
        # The description states the limit the verb applies (SPEC-3
        # section 1 guarantee 6, PLAN-0026 phase 3).
        assert f"{a.SUMMARY_MAX} characters" in spec["description"], tool.name


def test_the_unchanged_list_is_carried_by_the_schema():
    """SPEC-3 sections 4 and 5: amend_ruling and retire_ruling take an
    optional list of paths, each non-empty; propose_record takes none."""
    tools = {t.name: t.input_schema for t in tool_list()}
    assert "unchanged" not in tools["propose_record"]["properties"]
    for name in ("amend_ruling", "retire_ruling"):
        spec = tools[name]["properties"]["unchanged"]
        assert "unchanged" not in tools[name].get("required", []), name
        arrays = [b for b in spec.get("anyOf", [spec]) if b.get("type") == "array"]
        assert len(arrays) == 1, (name, spec)
        assert arrays[0]["items"] == {"type": "string", "minLength": 1}, name


# --- Schema cost and the read-only session -----------------------------


def test_the_three_verbs_are_exposed():
    assert {t.name for t in tool_list()} == {
        "propose_record", "amend_ruling", "retire_ruling",
    }


def test_the_mode_is_carried_by_the_schema(corpus):
    """D-18: the mode is required and never inferred. The schema says so,
    rather than the prose alone."""
    amend = next(t for t in tool_list() if t.name == "amend_ruling")
    assert amend.input_schema["properties"]["mode"]["enum"] == ["position", "metadata"]
    assert "mode" in amend.input_schema["required"]


def test_every_verb_declares_itself_not_read_only():
    for tool in tool_list():
        assert tool.annotations is not None, f"{tool.name} declares no annotations"
        assert tool.annotations.read_only_hint is False, tool.name


def test_required_strings_may_not_be_empty():
    """An empty id, path or record text is a malformed call. The schema
    refuses it before the verb runs. `mode` is exempt: its enum is a
    tighter constraint than a length. `summary` is exempt: an empty one
    is a rejection the caller iterates against, not a malformed call."""
    for tool in tool_list():
        for name in tool.input_schema.get("required", []):
            spec = tool.input_schema["properties"][name]
            if spec.get("type") == "string" and "enum" not in spec and name != "summary":
                assert spec.get("minLength") == 1, f"{tool.name}.{name}"


def test_write_schema_stays_within_budget():
    total = sum(
        len(t.model_dump_json(exclude_none=True, by_alias=True)) for t in tool_list()
    )
    assert total <= SCHEMA_BUDGET, f"{total} B over the {SCHEMA_BUDGET} B bound"


def test_a_read_only_session_loads_no_write_schema():
    """D-18 constraint 6. The retrieval server is a separate process and
    exposes five read tools; none of the verbs reaches it."""
    from radialrig import retrieval_server as rs

    read_tools = {"get_ruling", "list_rulings", "search_history", "check_docs"}
    exposed = {v.__name__ for v in a.VERBS}
    assert not (exposed & read_tools)
    assert all(not hasattr(rs, name) for name in exposed)


def test_the_handshake_names_the_installed_engine():
    """PLAN-0018 phase 1 (BUG-0013): the write server's `serverInfo`
    carries the installed engine's version, the read server's way."""
    from radialrig import mount as mnt
    from radialrig.tests.test_retrieval_server import handshake

    info = handshake(a.build_server())
    assert info.name == "radialrig-write"
    assert info.version == mnt.installed_version()


def test_the_handshake_says_when_to_call_the_write_verbs():
    """PLAN-0026 phase 5: two or three sentences at session start, naming
    every verb."""
    from radialrig.tests.test_retrieval_server import initialize, sentences

    said = initialize(a.build_server()).instructions
    assert said == a.INSTRUCTIONS
    assert 2 <= len(sentences(said)) <= 3, said
    for verb in a.VERBS:
        assert verb.__name__ in said


@pytest.mark.parametrize("rule", [
    "a direct edit under SPEC-1 section 8 is the fallback",
    "returns the ruling as one plain sentence",
])
def test_the_write_instructions_keep_the_route_maps_rule_7(rule):
    """PLAN-0026 phase 6 review (O-3): the start-up sentences give rule 7
    as the route map the mount writes gives it, so they state no looser
    fallback and no other summary (phase 5 prescription 1)."""
    from radialrig import mount as mnt

    seed = mnt._seed_bytes(mnt.SEED_SECTION_SOURCE).decode("utf-8")
    assert rule in " ".join(seed.split())
    assert rule in a.INSTRUCTIONS


def test_no_write_verb_asks_to_load_at_session_start():
    """PLAN-0026 phase 5 and SPEC-2: the start-up mark is the read
    tools' alone, so the write verbs stay behind a tool search."""
    for tool in tool_list():
        assert "anthropic/alwaysLoad" not in (tool.meta or {}), tool.name

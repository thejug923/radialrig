"""Seeded-defect tests for validate_docs.py.

Run:  uv run --with pytest pytest src/radialrig/tests/test_validate_docs.py -q

Each test seeds exactly one defect class into a temp tree and asserts the
matching check fails. A clean tree must pass. Per the verification rule,
every check is seen failing.
"""

from __future__ import annotations

import datetime as dt
import subprocess
import sys
from pathlib import Path

import pytest

from radialrig import validate_docs as v
from radialrig.tests.helpers import record, write

TODAY = dt.date(2026, 8, 14)


def make_tree(tmp_path: Path) -> Path:
    (tmp_path / "docs" / "decisions").mkdir(parents=True)
    (tmp_path / "docs" / "archive").mkdir(parents=True)
    return tmp_path


def checks_hit(root: Path, baseline: dict | None = None) -> set[str]:
    return {f.split()[0] for f in v.validate(root, today=TODAY, baseline=baseline or {})}


def git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=root, check=True, capture_output=True,
    )


def commit_all(root: Path) -> None:
    git(root, "init", "-q", "-b", "master")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "seed")


def test_clean_tree_passes(tmp_path):
    root = make_tree(tmp_path)
    write(root, "docs/decisions/D-90-test.md", record())
    assert v.validate(root, today=TODAY, baseline={}) == []


def test_c1_duplicate_in_force(tmp_path):
    root = make_tree(tmp_path)
    write(root, "docs/decisions/D-90-a.md", record())
    write(root, "docs/decisions/D-90-b.md", record())
    assert "C1" in checks_hit(root)


# D-28: depends-on is required. A record with no dependencies must say so
# with an explicit 'none', or C2 cannot tell "none" from "never recorded".
@pytest.mark.parametrize("field", ["owner", "depends-on"])
def test_c2_missing_field(tmp_path, field):
    root = make_tree(tmp_path)
    write(root, "docs/decisions/D-90-test.md", record(omit=field))
    assert "C2" in checks_hit(root)


def test_c2_bad_status_value(tmp_path):
    root = make_tree(tmp_path)
    write(root, "docs/decisions/D-90-test.md", record(status="current"))
    assert "C2" in checks_hit(root)


def not_utf8(text: str) -> bytes:
    """The record as an editor that writes cp1252 would save it."""
    return text.replace("Test.", "Caf\u00e9 said \u201cno\u201d.").encode("cp1252")


def test_c2_names_a_file_that_is_not_utf8_and_checks_the_rest(tmp_path):
    # docs-engine-01: one byte from another encoding used to raise out of
    # the validator, naming nothing. Now the file is named under C2 and
    # every other file is still checked.
    root = make_tree(tmp_path)
    write(root, "docs/decisions/D-90-test.md", record())
    (root / "docs/decisions/D-91-bad.md").write_bytes(not_utf8(record(rid="D-91")))
    write(root, "docs/decisions/D-92-broken.md", record(rid="D-92", omit="owner"))
    assert v.validate(root, today=TODAY, baseline={}) == [
        "C2 (metadata) docs/decisions/D-91-bad.md: file is not valid UTF-8",
        "C2 (metadata) docs/decisions/D-92-broken.md: missing required field 'owner'",
    ]


def test_a_committed_file_that_is_not_utf8_is_no_baseline_and_the_command_names_it(
    tmp_path, monkeypatch, capsys,
):
    # docs-engine-01: the baseline reader decodes the committed copy, so a
    # committed cp1252 file used to raise through it; now that file has no
    # prior state, and the command's own exit line names it.
    root = make_tree(tmp_path)
    write(root, "docs/decisions/D-90-test.md", record())
    (root / "docs/decisions/D-91-bad.md").write_bytes(not_utf8(record(rid="D-91")))
    commit_all(root)
    baseline = v.git_head_baseline(root)
    assert "docs/decisions/D-90-test.md" in baseline
    assert "docs/decisions/D-91-bad.md" not in baseline
    monkeypatch.setattr(
        sys, "argv", ["radialrig-validate", "--root", str(root), "--today", TODAY.isoformat()],
    )
    assert v.main() == 1
    out = capsys.readouterr().out
    assert "C2 (metadata) docs/decisions/D-91-bad.md: file is not valid UTF-8" in out
    assert "FAIL: 1 failure(s) across 2 governed file(s)" in out


def test_c3_wrong_first_line(tmp_path):
    root = make_tree(tmp_path)
    write(root, "docs/decisions/D-90-test.md", record(first_line="## Ruling"))
    assert "C3" in checks_hit(root)


def test_c4_broken_link(tmp_path):
    root = make_tree(tmp_path)
    write(
        root, "docs/decisions/D-90-test.md",
        record(body_extra="\nSee [missing](../nowhere.md).\n"),
    )
    assert "C4" in checks_hit(root)


def test_c4_ignores_links_in_code_spans(tmp_path):
    root = make_tree(tmp_path)
    write(
        root, "docs/decisions/D-90-test.md",
        record(body_extra="\nExample: `**Status: archived.** Replaced by [D-12](...).`\n"),
    )
    assert "C4" not in checks_hit(root)


REL = "docs/decisions/D-90-test.md"


def test_c5_illegal_transition(tmp_path):
    root = make_tree(tmp_path)
    write(root, REL, record(status="draft"))
    assert "C5" in checks_hit(root, {REL: {"status": "completed", "id": "D-90"}})


def test_c5_id_change(tmp_path):
    root = make_tree(tmp_path)
    write(root, REL, record(rid="D-91"))
    assert "C5" in checks_hit(root, {REL: {"status": "in-force", "id": "D-90"}})


def test_c5_new_file_has_no_prior_state(tmp_path):
    """A record absent from the baseline is new. C5 has nothing to compare
    and must not invent a failure."""
    root = make_tree(tmp_path)
    write(root, REL, record())
    assert v.validate(root, today=TODAY, baseline={}) == []


def test_git_baseline_reads_a_corpus_below_the_repository_root(tmp_path):
    """The PLAN-0003 Phase 1 defect, both halves.

    A corpus under `--root` must read its OWN prior state. Before the fix,
    `git show HEAD:<rel>` resolved against the repository root: it found
    nothing for a corpus in a subdirectory (C5 skipped in silence) and
    found the wrong file when a path collided (C5 compared an unrelated
    record). Here the repository root holds a decoy at the same relative
    path, so a resolution against the wrong root cannot pass this test.
    """
    make_tree(tmp_path)
    write(tmp_path, REL, record(rid="DECOY", status="in-force"))
    corpus = make_tree(tmp_path / "sub")
    write(corpus, REL, record(rid="D-90", status="in-force"))
    commit_all(tmp_path)

    baseline = v.git_head_baseline(corpus)
    assert baseline[REL]["id"] == "D-90", "read the decoy at the repository root"

    write(corpus, REL, record(rid="D-91", status="in-force"))
    failures = v.validate(corpus, today=TODAY, baseline=v.git_head_baseline(corpus))
    assert any(f.startswith("C5") and "'D-90' -> 'D-91'" in f for f in failures)


def test_git_baseline_raises_when_git_cannot_answer(tmp_path):
    """No silent empty baseline: an empty mapping means 'every record is
    new', which is the silence this check exists to end."""
    root = make_tree(tmp_path)
    write(root, REL, record())
    try:
        v.git_head_baseline(root)
    except v.BaselineUnavailable:
        return
    raise AssertionError("expected BaselineUnavailable outside a git repository")


def per_file_baseline(root: Path) -> dict:
    """The baseline as one `git show` per file reads it."""
    out = {}
    for path in v.governed_files(root):
        rel = path.relative_to(root).as_posix()
        fm = v.git_head_frontmatter(root, rel)
        if fm is not None:
            out[rel] = fm
    return out


def test_git_baseline_reads_governed_files_with_non_ascii_names_as_git_show_does(
    tmp_path, monkeypatch,
):
    """A committed record with an accented or CJK name still has its prior
    state, and an uncommitted one with such a name still has none. Each
    such name is read with its own `git show`, as before the batch, while
    the plain names beside them are read in the batch."""
    root = make_tree(tmp_path)
    write(root, "docs/decisions/D-90-café.md", record(rid="D-90"))
    write(root, "docs/decisions/D-91-東京.md", record(rid="D-91", scope="other"))
    write(root, "docs/decisions/D-93-plain.md", record(rid="D-93", scope="fourth"))
    commit_all(root)
    write(root, "docs/decisions/D-92-naïve.md", record(rid="D-92", scope="third"))

    asked = []
    real_show = v.git_head_frontmatter

    def show(root_, rel):
        asked.append(rel)
        return real_show(root_, rel)

    monkeypatch.setattr(v, "git_head_frontmatter", show)
    rels = [p.relative_to(root).as_posix() for p in v.governed_files(root)]
    batch = v._batch_head_frontmatter(root, rels)
    monkeypatch.undo()
    assert batch is not None, "the batch fell back for every name"
    assert sorted(asked) == sorted(rel for rel in rels if not rel.isascii())
    assert batch["docs/decisions/D-90-café.md"]["id"] == "D-90"
    assert batch["docs/decisions/D-91-東京.md"]["id"] == "D-91"
    assert batch["docs/decisions/D-93-plain.md"]["id"] == "D-93"
    assert "docs/decisions/D-92-naïve.md" not in batch
    assert batch == per_file_baseline(root) == v.git_head_baseline(root)


def test_git_baseline_answers_as_git_show_for_a_name_git_show_reads_as_revision_syntax(tmp_path):
    """`git show` reads `^-` in an argument as revision syntax and fails,
    where the batch would read the same name as a path. The baseline
    keeps `git show`'s answer for such a name."""
    root = make_tree(tmp_path)
    write(root, "docs/decisions/D-90-a^-b.md", record(rid="D-90"))
    write(root, "docs/decisions/D-91-plain.md", record(rid="D-91", scope="other"))
    commit_all(root)
    expected = per_file_baseline(root)
    assert "docs/decisions/D-91-plain.md" in expected
    assert v.git_head_baseline(root) == expected


def test_git_baseline_falls_back_to_one_read_per_file_when_the_batch_output_ends_early(
    tmp_path, monkeypatch,
):
    """Output cut short can't be matched to its names, so every file is
    read with `git show` and the answer is the same."""
    root = make_tree(tmp_path)
    for n in range(90, 94):
        write(root, f"docs/decisions/D-{n}-test.md", record(rid=f"D-{n}", scope=f"s{n}"))
    commit_all(root)
    expected = per_file_baseline(root)
    assert len(expected) == 4

    real_run = subprocess.run

    def cut_short(cmd, *args, **kwargs):
        out = real_run(cmd, *args, **kwargs)
        if cmd[:2] == ["git", "cat-file"]:
            out.stdout = out.stdout[: len(out.stdout) // 2]
        return out

    monkeypatch.setattr(v.subprocess, "run", cut_short)
    rels = [p.relative_to(root).as_posix() for p in v.governed_files(root)]
    assert v._batch_head_frontmatter(root, rels) is None
    assert v.git_head_baseline(root) == expected


def test_c6_stale_last_verified(tmp_path):
    root = make_tree(tmp_path)
    write(root, "docs/decisions/D-90-test.md", record(last_verified="2026-01-01"))
    assert "C6" in checks_hit(root)


@pytest.mark.parametrize(("rel", "first_line"), [
    pytest.param(
        "docs/decisions/D-90-test.md",
        "**Status: archived.** This is a record of a past position, not an instruction.",
        id="archived outside the archive",
    ),
    pytest.param("docs/archive/D-90-test.md", "**Status: archived.**", id="archived voice line"),
])
def test_c7_archived_record(tmp_path, rel, first_line):
    root = make_tree(tmp_path)
    write(root, rel, record(status="archived", first_line=first_line))
    assert "C7" in checks_hit(root)


def test_c7_nonarchived_inside_archive(tmp_path):
    root = make_tree(tmp_path)
    write(root, "docs/archive/D-90-test.md", record(status="in-force"))
    assert "C7" in checks_hit(root)


# --- Head sentence wrapping (PLAN-0003 Phase 1, gap G8) ----------------
#
# SPEC-1 sections 5 and 6 print the head sentence wrapped across lines.
# An author who copies the spec's own layout must pass C3 and C7; only a
# genuinely missing pointer or fence phrase may fail them.

WRAPPED_HEAD = (
    "**Status: archived.** This is a record of a past position, not an\n"
    "instruction. The current ruling is D-91."
)


def test_c3_c7_accept_a_wrapped_head_sentence(tmp_path):
    root = make_tree(tmp_path)
    write(
        root, "docs/archive/D-90-past.md",
        record(status="archived", replaced_by="D-91", first_line=WRAPPED_HEAD),
    )
    assert v.validate(root, today=TODAY, baseline={}) == []


@pytest.mark.parametrize(("first_line", "check"), [
    pytest.param(
        "**Status: archived.** This is a record of a past\nposition, not an instruction.",
        "C3", id="C3, the replaced-by pointer absent",
    ),
    pytest.param(
        "**Status: archived.** Replaced by D-91. A past\nposition.",
        "C7", id="C7, the fence phrase absent",
    ),
])
def test_a_wrapped_head_missing_its_part_still_fails(tmp_path, first_line, check):
    root = make_tree(tmp_path)
    write(
        root, "docs/archive/D-90-past.md",
        record(status="archived", replaced_by="D-91", first_line=first_line),
    )
    assert check in checks_hit(root)


# --- PLAN-0017 phase 7 (tests-04): C2 with no frontmatter block at all --

def test_c2_a_file_whose_first_line_is_not_a_fence(tmp_path):
    # The one C2 arm nothing seeded: a governed file with no opening
    # fence has no frontmatter to check, and C2 names it as such rather
    # than every later check passing over a record that governs nothing.
    root = make_tree(tmp_path)
    write(root, "docs/decisions/D-90-test.md", "# no frontmatter\n" + record())
    assert v.validate(root, today=TODAY, baseline={}) == [
        "C2 (metadata) docs/decisions/D-90-test.md: no parseable frontmatter block",
    ]


def test_c2_a_file_whose_fence_is_never_closed(tmp_path):
    # The same arm from the other side: an opening fence with no closing
    # one parses as no block, not as a block that runs to the end.
    root = make_tree(tmp_path)
    unclosed = record().replace("\n---\n\n", "\n\n", 1)
    assert unclosed.count("---") == 1
    write(root, "docs/decisions/D-90-test.md", unclosed)
    assert v.validate(root, today=TODAY, baseline={}) == [
        "C2 (metadata) docs/decisions/D-90-test.md: no parseable frontmatter block",
    ]

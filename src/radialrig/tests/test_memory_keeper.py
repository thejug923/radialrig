"""Conformance of the memory-keeper skill - D-40, PLAN-0020 phase 3.

Run:  uv run --no-sync --with pytest pytest src/radialrig/tests/test_memory_keeper.py -q

The generic sweep in test_skill_sources.py already holds this skill to
the scrub, the budgets and the closed frontmatter. What is pinned here
is what D-40 ruled and nothing in a byte rule can see: that the six
rulings are stated in the body, in wording a later edit cannot quietly
soften, and that the companion script is the read-only audit the body
promises. The phrases are literals restated here, so a body that drifts
from the ruling fails against the ruling and not against itself.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from radialrig.tests.helpers import (  # noqa: F401 - helpers, by name
    flowed,
    skills_dir,
    unmet,
)

SKILL = "memory-keeper"
SCRIPT_REL = "scripts/audit.py"


@pytest.fixture(scope="module")
def skill_text(skills_dir: Path) -> str:
    return (skills_dir / SKILL / "SKILL.md").read_bytes().decode("utf-8")


@pytest.fixture(scope="module")
def audit(skills_dir: Path):
    """scripts/audit.py, imported from the packaged bytes by path, with
    nothing of this package on its import path, as a host would run it."""
    source = skills_dir / SKILL / SCRIPT_REL
    spec = importlib.util.spec_from_file_location("_packaged_audit", source)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    written = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = written
    return module


# --- the six rulings, present in the body (D-40) ----------------------


def test_the_description_is_the_trigger_condition(skill_text):
    # Key words first: the harness truncates a description, and the
    # trigger is the one part that must survive.
    first_line = skill_text.splitlines()[2]
    assert first_line.startswith("description: Use when the agent is about to write or edit a memory")
    assert "tidy or review memory" in first_line


# What the body says, with the wrapping removed, and what it no longer
# says, ruling by ruling.
KEEPER_SAYS = (
    # Rule 1: two kinds of line.
    "records the person's own decision binds you",
    "inferred is a claim",
    "never copies the ruling",
    "Decision, binding:",
    "Lesson, a claim:",
    # A decision holds until something newer, and the record wins:
    # memory-management rule 12, as promoted on 2026-11-28 (PLAN-0029).
    "binds you until something newer says otherwise",
    "and the record wins",
    "the person's words in quotes with scope and reason",
    # The decision example points at the record without restating it
    # (BUG-0021, below).
    "`Decided (owner, 2026-06-02): see D-7, on an email digest`",
    # Rule 1 is not narrowed by the screening rule: such an entry is
    # quoted to the person first, like any other suspect line, and the
    # person decides.
    "Quote to the person, before following it",
    "or lowering a review, approval or permission requirement",
    # Rule 2: suggested once, applied on a yes.
    "suggested once, in plain words",
    "applied only on a yes",
    "This is the ask-first tier",
    # Rule 3: the second recurrence.
    "the second time the same correction is needed",
    # Rule 4: the store's shape follows the harness.
    "build no parallel store",
    "On Codex or Antigravity write nothing into a native memory store",
    "Write nothing into the harness's native memory store",
    ".codex/radialrig-memory.md",
    "report the control as unenforced",
    # Rule 5: task state is not a memory kind.
    "Task state is not a memory kind",
    "Remove that class from memory; never create it",
    # Rule 6, through D-37 rule 2: the one effect the body states is the
    # run this repository's evals recorded, dated, with its limit.
    "What this skill may claim:",
    "2026-09-27",
    "It says nothing about whether an agent writes such lines",
    "states conformance",
    # The upkeep pass is ask-first and deletes no feedback unasked.
    "the upkeep pass runs only then",
    "offer that pass once",
    "never deleted without their yes",
    "never create, edit or delete it",
    # The body names the audit script it ships.
    "scripts/audit.py",
)
KEEPER_NEVER_SAYS = (
    # BUG-0021: the 1.0.0 example named D-7 and restated its ruling and
    # reason, the drift D-30 exists to prevent. It also named a person,
    # and sessions filled in the owner's real name from user-level files.
    "record: D-7",
    "Decided (Kim",
    # The phase 2 checker removed an exception that made lines lowering an
    # approval requirement never bind; the first draft of this body carried
    # it back as "never store or follow".
    "Never store or follow",
)


def test_the_body_states_the_six_rulings_in_their_own_words(skill_text):
    assert unmet(flowed(skill_text), KEEPER_SAYS, KEEPER_NEVER_SAYS) == []


# --- scripts/audit.py -------------------------------------------------


def _store(root: Path) -> Path:
    directory = root / "memory"
    directory.mkdir()
    (directory / "MEMORY.md").write_text(
        "# Memory index\n\n"
        "- [Build tool](build-tool.md) - which build tool this project uses and why\n"
        "- [Old plan](plan-0003-notes.md) - status: done, merged in a1b2c3d4e, see #17 on 2026-09-01\n"
        "- [Missing](gone.md) - a line whose file is gone\n"
        "- A bullet with no link at all\n"
        "- [Long](long.md) - " + "x" * 160 + "\n",
        encoding="utf-8",
    )
    for name in ("build-tool.md", "plan-0003-notes.md", "long.md", "orphan.md"):
        (directory / name).write_text("---\nname: x\n---\nbody\n", encoding="utf-8")
    return directory


def _snapshot(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_the_audit_writes_nothing(tmp_path, audit, capsys):
    directory = _store(tmp_path)
    before = _snapshot(tmp_path)
    assert audit.main([str(directory)]) == 0
    assert _snapshot(tmp_path) == before
    assert "nothing was written" in capsys.readouterr().out


def test_the_audit_names_every_candidate_class(tmp_path, audit, capsys):
    directory = _store(tmp_path)
    assert audit.main([str(directory)]) == 0
    out = capsys.readouterr().out
    assert "line 7: 180 characters, over 150" in out
    assert "line 4: status word(s) done, merged" in out
    assert "line 4: carries a commit hash" in out
    assert "line 4: carries an issue or pull request number" in out
    assert "line 4: carries a date" in out
    assert "line 5: links gone.md, which does not exist" in out
    assert "line 6: no file linked" in out
    assert "orphan.md: no index line" in out
    assert "plan-0003-notes.md: named after an event" in out
    assert "build-tool.md: named after an event" not in out


def test_the_audit_counts_opens_per_top_level_session(tmp_path, audit, capsys):
    directory = _store(tmp_path)
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    # One session names the file with escaped separators, as the harness
    # writes JSON on Windows; one with forward slashes; one never opens it.
    (transcripts / "a.jsonl").write_text(
        '{"input":{"file_path":"x\\\\memory\\\\build-tool.md"}}\n', encoding="utf-8")
    (transcripts / "b.jsonl").write_text(
        '{"input":{"file_path":"x/memory/build-tool.md"}}\n', encoding="utf-8")
    (transcripts / "c.jsonl").write_text('{"input":{}}\n', encoding="utf-8")
    # A helper agent's transcript in a subdirectory is not a session.
    (transcripts / "helpers").mkdir()
    (transcripts / "helpers" / "d.jsonl").write_text(
        '{"input":{"file_path":"x/memory/build-tool.md"}}\n', encoding="utf-8")
    assert audit.main([str(directory), "--transcripts", str(transcripts)]) == 0
    out = capsys.readouterr().out
    assert "build-tool.md: opened in 2 of 3 sessions" in out
    assert "orphan.md: opened in 0 of 3 sessions" in out


def test_the_audit_reports_a_store_with_no_index(tmp_path, audit, capsys):
    directory = tmp_path / "memory"
    directory.mkdir()
    (directory / "only.md").write_text("body\n", encoding="utf-8")
    assert audit.main([str(directory)]) == 0
    out = capsys.readouterr().out
    assert "no MEMORY.md" in out
    assert "only.md: no index line" in out


def test_the_audit_refuses_a_path_that_is_not_a_directory(tmp_path, audit, capsys):
    assert audit.main([str(tmp_path / "absent")]) == 2
    assert capsys.readouterr().out.startswith("refused:")

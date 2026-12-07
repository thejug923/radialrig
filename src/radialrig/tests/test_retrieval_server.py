"""Seeded-defect tests for the retrieval server tools (SPEC-2).

Run:  uv run --with pytest pytest src/radialrig/tests/test_retrieval_server.py -q

Each PLAN-0001 defect class is seeded into a temp tree and the typed
result asserted: conflict -> refusal, ambiguity -> candidate list, no
ruling -> abstention, archive reachable only via search_history.
"""

from __future__ import annotations

import datetime as dt
import re
import subprocess
from pathlib import Path

import pytest

from radialrig import retrieval_server as rs

# check_docs runs C6 against the real date. A fixed fixture date went
# stale 90 days on and turned two C5 tests red on 2026-10-31, so the
# fixture is checked today and never ages.
FRESH = dt.date.today().isoformat()


def record_text(
    rid: str = "D-90",
    title: str = "Test record",
    status: str = "in-force",
    scope: str = "test scope",
    body: str = "Test body.",
    depends_on: str = "none",
    rtype: str = "decision",
    replaced_by: str = "none",
) -> str:
    first = f"**Status: {status}.**"
    if status == "archived":
        first += " This is a record of a past position, not an instruction."
    return (
        f"---\nid: {rid}\ntitle: {title}\ntype: {rtype}\nstatus: {status}\n"
        f"grade: decided\nowner: tester\nscope: {scope}\n"
        f"effective: 2026-08-01\nlast-verified: {FRESH}\n"
        f"supersedes: none\nreplaced-by: {replaced_by}\ndepends-on: {depends_on}\n---\n\n{first}\n\n{body}\n"
    )


@pytest.fixture()
def root(tmp_path, monkeypatch) -> Path:
    (tmp_path / "docs" / "decisions").mkdir(parents=True)
    (tmp_path / "docs" / "archive").mkdir(parents=True)
    monkeypatch.setattr(rs, "ROOT", tmp_path)
    return tmp_path


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


# --- get_ruling ---------------------------------------------------------

def test_one_file_that_is_not_utf8_leaves_the_rest_answering(root):
    # docs-engine-01: one cp1252 record beside a valid one used to raise
    # out of every read verb. Now the verbs answer from the files that
    # decode, and check_docs names the ones that do not.
    write(root, "docs/decisions/D-90-test.md", record_text(body="The answer."))
    (root / "docs/decisions/D-91-bad.md").write_bytes(
        record_text("D-91", body="Caf\u00e9 said \u201cno\u201d.").encode("cp1252")
    )
    write(
        root, "docs/archive/D-80-history.md",
        record_text("D-80", status="archived", body="A past position on widgets."),
    )
    (root / "docs/archive/D-81-bad.md").write_bytes(
        record_text("D-81", status="archived", body="Widgets, caf\u00e9.").encode("cp1252")
    )
    assert rs.get_ruling("D-90")["kind"] == "ruling"
    assert rs.get_ruling("D-91")["kind"] == "no_ruling"
    assert [r["id"] for r in rs.list_rulings()["records"]] == ["D-90"]
    history = rs.search_history("widgets")
    assert [m["path"] for m in history["matches"]] == ["docs/archive/D-80-history.md"]
    check = rs.check_docs()
    assert check["ok"] is False
    assert "C2 (metadata) docs/decisions/D-91-bad.md: file is not valid UTF-8" in check["failures"]
    assert "C2 (metadata) docs/archive/D-81-bad.md: file is not valid UTF-8" in check["failures"]


def test_ruling_returns_record_content(root):
    write(root, "docs/decisions/D-90-test.md", record_text(body="The answer."))
    out = rs.get_ruling("D-90")
    assert out["kind"] == "ruling"
    assert out["id"] == "D-90"
    assert "The answer." in out["body"]


def test_ruling_result_carries_status(root):
    # SPEC-2 s1: the caller must be able to tell an in-force answer from
    # a completed summary without parsing the body.
    write(root, "docs/decisions/D-90-test.md", record_text())
    assert rs.get_ruling("D-90")["status"] == "in-force"


def test_completed_plan_summary_reachable_by_key_only(root):
    # D-26: a closed plan's summary answers its exact key, and nothing
    # else — free text must not resurrect it.
    text = record_text("PLAN-0090", "Closed plan", status="completed",
                       body="Closure summary with peculiar wording.")
    text = text.replace("type: decision", "type: plan")
    write(root, "docs/plans/PLAN-0090-test.md", text)
    keyed = rs.get_ruling("PLAN-0090")
    assert keyed["kind"] == "ruling"
    assert keyed["status"] == "completed"
    assert rs.get_ruling("peculiar wording")["kind"] == "no_ruling"


def test_conflict_is_refusal_without_content(root):
    write(root, "docs/decisions/D-90-a.md", record_text(body="Secret A"))
    write(root, "docs/decisions/D-90-b.md", record_text(body="Secret B"))
    out = rs.get_ruling("D-90")
    assert out["kind"] == "conflict"
    assert "body" not in out
    assert "Secret" not in str(out)


def test_ambiguity_lists_candidates_without_content(root):
    write(root, "docs/decisions/D-90-a.md", record_text("D-90", "Archive exclusion", body="Secret alpha"))
    write(root, "docs/decisions/D-91-b.md", record_text("D-91", "Archive voice", body="Secret beta"))
    out = rs.get_ruling("archive")
    assert out["kind"] == "ambiguous"
    assert out["candidates"] == [
        {"id": "D-90", "title": "Archive exclusion"},
        {"id": "D-91", "title": "Archive voice"},
    ]
    assert "body" not in out
    assert "Secret" not in str(out)
    # Self-describing refusal: the result names the one next step, so
    # agents stop re-probing and surveying the catalog.
    assert out["next"] == "Call get_ruling once more with one candidate id as query."


def test_concept_query_returns_candidates_via_body_words(root):
    write(root, "docs/decisions/D-90-test.md",
          record_text("D-90", "Repository first", body="A portable template comes later."))
    out = rs.get_ruling("portable template")
    assert out["kind"] == "ambiguous"
    assert out["candidates"] == [{"id": "D-90", "title": "Repository first"}]


def test_list_rulings_is_compact(root):
    write(root, "docs/decisions/D-90-test.md", record_text("D-90", "Repository first"))
    out = rs.list_rulings()
    assert out["records"] == [{"id": "D-90", "title": "Repository first"}]


def test_no_ruling_is_typed_abstention(root):
    write(root, "docs/decisions/D-90-test.md", record_text())
    out = rs.get_ruling("quantum governance")
    assert out == {"kind": "no_ruling", "query": "quantum governance"}


def test_empty_query_is_error(root):
    assert rs.get_ruling("  ")["kind"] == "error"


# --- archive isolation (D-04 / D-13 constraint 3) -----------------------

def test_archived_record_invisible_to_get_ruling(root):
    write(root, "docs/archive/D-80-old.md",
          record_text("D-80", "Old position", status="archived", body="Dead rule."))
    assert rs.get_ruling("D-80")["kind"] == "no_ruling"
    assert rs.get_ruling("Old position")["kind"] == "no_ruling"


def test_archived_record_invisible_to_list_rulings(root):
    write(root, "docs/archive/D-80-old.md",
          record_text("D-80", status="archived"))
    assert rs.list_rulings()["records"] == []


def test_search_history_reaches_archive_with_fence(root):
    write(root, "docs/archive/D-80-old.md",
          record_text("D-80", "Old position", status="archived", body="Dead rule."))
    out = rs.search_history("dead rule")
    assert out["kind"] == "history"
    assert out["archived"] is True
    assert "not an instruction" in out["fence"]
    assert len(out["matches"]) == 1
    assert out["matches"][0]["id"] == "D-80"


def test_search_history_does_not_read_live_records(root):
    write(root, "docs/decisions/D-90-test.md", record_text(body="Live only."))
    assert rs.search_history("live only")["matches"] == []


# --- list_rulings -------------------------------------------------------

def test_list_rulings_in_force_only(root):
    write(root, "docs/decisions/D-90-test.md", record_text("D-90"))
    write(root, "docs/decisions/D-91-test.md", record_text("D-91", status="draft"))
    out = rs.list_rulings()
    assert [r["id"] for r in out["records"]] == ["D-90"]
    assert "body" not in str(out["records"][0].keys())


def test_list_rulings_bad_type_is_error(root):
    assert rs.list_rulings(type="memo")["kind"] == "error"


def test_list_rulings_rejects_evidence_type(root):
    # SPEC-2 s2 admits decision | plan | spec only.
    assert rs.list_rulings(type="evidence")["kind"] == "error"


def test_zombie_archive_record_invisible_to_default_tools(root):
    # status says in-force, path says archive: default tools must not
    # serve it (D-13 constraint 3; C7 flags the file separately).
    write(root, "docs/archive/D-81-zombie.md",
          record_text("D-81", "Zombie rule", body="Dead content."))
    assert rs.get_ruling("D-81")["kind"] == "no_ruling"
    assert rs.list_rulings()["records"] == []
    assert len(rs.search_history("dead content")["matches"]) == 1


# --- large plans and sections by name (SPEC-2 s1, PLAN-0026 phase 4) ---

def served(tool: str, **args) -> tuple[dict, int]:
    """A tool's answer as a client receives it, and its length as sent."""
    import asyncio
    import json

    result = asyncio.run(rs.build_server().call_tool(tool, args))
    text = result.content[0].text
    return json.loads(text), len(text)


def plan_text(rid: str, title: str, body: str) -> str:
    return record_text(rid, title, body=body).replace("type: decision", "type: plan")


def whole(body: str) -> str:
    """The `body` the server serves for a fixture record whole."""
    return f"\n**Status: in-force.**\n\n{body}"


FILLER = "Run notes. " * 2000  # 22,000 characters on one line


BIG_PLAN = (
    "# PLAN-0090: Big plan\n\n"
    "## Objective\n\nShip it.\n\n"
    "## Phase 1: Build\n\n```text\n### Not a heading\n## Nor this\n```\n\n"
    "## Execution log\n\nPhases append here.\n\n"
    "### First run\n\n" + FILLER + "\n\n"
    "### Rerun\n\nThe first rerun.\n\n"
    "### Second run\n\n" + FILLER + "\n\n"
    "### Rerun\n\nThe second rerun.\n\n"
    "## History\n\n- An older version."
)


def test_a_large_plan_leaves_out_its_log_entries_and_lists_them(root):
    write(root, "docs/plans/PLAN-0090-big.md", plan_text("PLAN-0090", "Big plan", BIG_PLAN))
    full = whole(BIG_PLAN)
    out, sent = served("get_ruling", query="PLAN-0090")
    assert out["kind"] == "ruling"
    assert out["body"] == full[:full.index("### First run")] + full[full.index("## History"):]
    assert out["omitted"] == ["First run", "Rerun", "Second run"]
    assert "section" in out["next"]
    assert sent <= 40_000 < len(full)
    assert served("get_ruling", query="big plan")[0] == out
    assert served("get_ruling", query="PLAN-0090", section="First run")[0]["body"] == (
        "### First run\n\n" + FILLER + "\n\n"
    )
    rerun, _ = served("get_ruling", query="PLAN-0090", section=" rerun ")
    assert rerun == {
        "kind": "section", "id": "PLAN-0090", "title": "Big plan",
        "status": "in-force", "path": "docs/plans/PLAN-0090-big.md", "section": "rerun",
        "body": "### Rerun\n\nThe first rerun.\n\n### Rerun\n\nThe second rerun.\n\n",
    }
    # A heading inside a fence is text, not a heading.
    assert served("get_ruling", query="PLAN-0090", section="Phase 1: Build")[0]["body"] == (
        "## Phase 1: Build\n\n```text\n### Not a heading\n## Nor this\n```\n\n"
    )
    assert served("get_ruling", query="PLAN-0090", section="Not a heading")[0]["kind"] == "no_section"


def test_a_log_of_plain_paragraphs_is_left_out_whole(root):
    body = (
        "# PLAN-0091: Paragraph log\n\n## Objective\n\nShip it.\n\n"
        "## Review, repair and execution log\n\n" + FILLER + "\n\n" + FILLER + "\n\n"
        "## History\n\n- An older version."
    )
    write(root, "docs/plans/PLAN-0091-paras.md", plan_text("PLAN-0091", "Paragraph log", body))
    full = whole(body)
    out, sent = served("get_ruling", query="PLAN-0091")
    start, end = full.index("## Review"), full.index("## History")
    assert out["body"] == full[:start] + full[end:]
    assert out["omitted"] == ["Review, repair and execution log"]
    assert sent <= 40_000
    log, _ = served("get_ruling", query="PLAN-0091", section="review, repair and execution log")
    assert log["body"] == full[start:end]


@pytest.mark.parametrize("body, names", [
    (
        "# PLAN-0092: No log\n\n## Objective\n\nShip it.\n\n"
        "## Phase 1\n\n" + FILLER + "\n\n" + FILLER + "\n\n## Phase 2\n\nMore.",
        ["Objective", "Phase 1", "Phase 2"],
    ),
    (
        "# PLAN-0092: Long phase\n\n## Objective\n\nShip it.\n\n"
        "## Phase 1\n\n" + FILLER + "\n\n" + FILLER + "\n\n"
        "## Execution log\n\nIntro.\n\n### Run\n\nShort.",
        ["Objective", "Phase 1", "Execution log"],
    ),
], ids=["no-log", "still-too-large"])
def test_a_plan_still_too_large_ends_before_its_first_section(root, body, names):
    write(root, "docs/plans/PLAN-0092-cut.md", plan_text("PLAN-0092", "Cut plan", body))
    full = whole(body)
    out, sent = served("get_ruling", query="PLAN-0092")
    assert out["body"] == full[:full.index("## Objective")]
    assert out["omitted"] == names
    assert sent <= 40_000
    assert served("get_ruling", query="PLAN-0092", section="Phase 1")[0]["kind"] == "section"


def test_a_plan_under_the_limit_comes_back_whole(root):
    # The limit counts characters as the server sends them. Python's
    # json.dumps would count each dash as six and cut this plan.
    body = (
        "# PLAN-0093: Small plan\n\n## Objective\n\n" + "dash — " * 4500 + "\n\n"
        "## Execution log\n\n### Run\n\nShort."
    )
    write(root, "docs/plans/PLAN-0093-small.md", plan_text("PLAN-0093", "Small plan", body))
    out, sent = served("get_ruling", query="PLAN-0093")
    assert sent <= 40_000
    assert set(out) == {
        "kind", "id", "title", "status", "scope", "effective", "last_verified", "path", "body",
    }
    assert out["body"] == whole(body)


def test_a_section_by_name_on_a_decision(root):
    write(root, "docs/decisions/D-90-test.md", record_text(
        body="## Ruling\n\nDo X.\n\n## Why\n\nBecause.\n\n### Detail\n\nMore."))
    out, _ = served("get_ruling", query="D-90", section="ruling")
    assert out["kind"] == "section"
    assert out["body"] == "## Ruling\n\nDo X.\n\n"
    assert served("get_ruling", query="D-90", section="why")[0]["body"] == (
        "## Why\n\nBecause.\n\n### Detail\n\nMore."
    )
    # Outside an execution log a ### heading is not a name.
    assert served("get_ruling", query="D-90", section="Detail")[0] == {
        "kind": "no_section", "id": "D-90", "section": "Detail", "sections": ["Ruling", "Why"],
    }
    assert served("get_ruling", query="D-90", section="   ")[0]["kind"] == "error"
    assert served("get_ruling", query="D-90", section="")[0]["kind"] == "error"
    assert served("get_ruling", query="nothing like it", section="Ruling")[0]["kind"] == "no_ruling"


def test_search_history_matches_every_word_in_any_order(root):
    write(root, "docs/archive/A-1.md", record_text("A-1", status="archived", body="Beta came. Then alpha."))
    write(root, "docs/archive/A-2.md", record_text("A-2", status="archived", body="Alpha only."))
    write(root, "docs/archive/A-3.md", record_text("A-3", status="archived", body="An alpha beta pair."))
    out = rs.search_history("ALPHA beta")
    assert [m["id"] for m in out["matches"]] == ["A-1", "A-3"]
    text = (root / "docs/archive/A-1.md").read_text(encoding="utf-8")
    pos = text.lower().find("beta")
    assert out["matches"][0]["excerpt"] == text[max(0, pos - 150):][:300]


def test_search_history_centers_on_the_whole_phrase_where_the_file_holds_it(root):
    write(root, "docs/archive/A-1.md", record_text(
        "A-1", status="archived", body="A rule first. " + "x" * 400 + " Then the dead rule."))
    text = (root / "docs/archive/A-1.md").read_text(encoding="utf-8")
    pos = text.lower().find("dead rule")
    assert rs.search_history("dead rule")["matches"][0]["excerpt"] == text[pos - 150:pos + 150]


def test_read_schema_stays_within_budget():
    # SPEC-2: fixed schema cost for all six tools at or under 4,000
    # bytes, counted fully loaded.
    import asyncio

    tools = asyncio.run(rs.build_server().list_tools())
    total = sum(
        len(t.model_dump_json(exclude_none=True, by_alias=True)) for t in tools
    )
    assert total <= 4000, f"{total} B over the 4,000 B bound"


def test_resolve_root_honors_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("RADIALRIG_DOCS_ROOT", str(tmp_path))
    assert rs.resolve_root() == tmp_path


def test_resolve_root_walks_up_to_the_marked_root(monkeypatch, tmp_path):
    # Without the override the root is the nearest ancestor carrying a
    # marker, so the engine finds the host it was mounted onto rather
    # than its own install location.
    monkeypatch.delenv("RADIALRIG_DOCS_ROOT", raising=False)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "spec.md").write_text("x", encoding="utf-8")
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert rs.resolve_root(nested) == tmp_path.resolve()


def test_resolve_root_requires_the_manifest_file_not_the_bare_directory(
    monkeypatch, tmp_path
):
    # Other software also uses a .radialrig directory (a home-directory
    # collision exists in the wild), so only the mount manifest file
    # marks a corpus root.
    monkeypatch.delenv("RADIALRIG_DOCS_ROOT", raising=False)
    (tmp_path / ".radialrig").mkdir()
    nested = tmp_path / "a"
    nested.mkdir()
    assert rs.resolve_root(nested) == nested.resolve()
    (tmp_path / ".radialrig" / "mount.json").write_text("{}", encoding="utf-8")
    assert rs.resolve_root(nested) == tmp_path.resolve()


def test_build_server_registers_exactly_six_tools():
    pytest.importorskip("mcp")
    import asyncio

    tools = asyncio.run(rs.build_server().list_tools())
    assert sorted(t.name for t in tools) == [
        "check_docs", "get_dependencies", "get_guidance", "get_ruling",
        "list_rulings", "search_history",
    ]


# --- get_guidance (D-32, SPEC-2 s5) -------------------------------------

def guidance_text(
    topic: str = "context-rot",
    pillar: str = "agent-focus",
    load_when: str | None = "Work runs long.",
    evidence: str = "./context-rot.md",
    body: str = "- Rule one.",
) -> str:
    fm = [f"topic: {topic}", f"pillar: {pillar}", "audience: agent"]
    if load_when is not None:
        fm.append(f"load-when: {load_when}")
    if evidence:
        fm.append(f"evidence: {evidence}")
    fm += ["date: 2026-08-17", "status: final"]
    return "---\n" + "\n".join(fm) + "\n---\n\n# Rules\n\n" + body + "\n"


def test_guidance_catalog_is_built_from_the_files(root):
    write(root, "research/agent-focus/context-rot/guidance.md", guidance_text())
    write(root, "research/human-focus/expectation/guidance.md",
          guidance_text("expectation", "human-focus", "Scoping a task.", "./expectation.md"))
    out = rs.get_guidance()
    assert out["kind"] == "guidance_catalog"
    assert out["topics"] == [
        {"topic": "context-rot", "pillar": "agent-focus", "load_when": "Work runs long."},
        {"topic": "expectation", "pillar": "human-focus", "load_when": "Scoping a task."},
    ]
    assert out["refused"] == []


def test_guidance_topic_returns_body_and_evidence_pointer(root):
    write(root, "research/agent-focus/context-rot/guidance.md", guidance_text())
    out = rs.get_guidance("context-rot")
    assert out["kind"] == "guidance"
    assert "Rule one." in out["body"]
    # The pointer is repo-relative; the caller reads the evidence file
    # itself, and only to verify or extend a rule.
    assert out["evidence"] == "research/agent-focus/context-rot/context-rot.md"
    assert out["path"] == "research/agent-focus/context-rot/guidance.md"


def test_unknown_topic_is_typed_abstention_with_the_topic_list(root):
    write(root, "research/agent-focus/context-rot/guidance.md", guidance_text())
    out = rs.get_guidance("quantum")
    assert out["kind"] == "no_guidance"
    assert out["topics"] == ["context-rot"]


def test_a_directory_named_guidance_is_not_served(root):
    # rglob also matches directories; only files are guidance. A
    # directory named guidance.md must not crash the catalog read.
    write(root, "research/agent-focus/context-rot/guidance.md", guidance_text())
    (root / "research" / "human-focus" / "guidance.md").mkdir(parents=True)
    out = rs.get_guidance()
    assert out["kind"] == "guidance_catalog"
    assert [t["topic"] for t in out["topics"]] == ["context-rot"]


def test_oversized_guidance_is_refused_not_discovered(root):
    # D-32: the size bound is checked where the catalog is built.
    from radialrig.doc_core import GUIDANCE_LINE_BOUND

    big = "- A rule.\n" * (GUIDANCE_LINE_BOUND + 1)
    write(root, "research/agent-focus/context-rot/guidance.md",
          guidance_text(body=big))
    catalog = rs.get_guidance()
    assert catalog["topics"] == []
    assert len(catalog["refused"]) == 1
    assert catalog["refused"][0]["topic"] == "context-rot"
    assert "bound" in catalog["refused"][0]["reason"]
    out = rs.get_guidance("context-rot")
    assert out["kind"] == "refused"
    assert "body" not in out
    assert "A rule." not in str(out)


def test_guidance_without_trigger_is_refused(root):
    # D-32: the file describes itself; one without a trigger cannot.
    write(root, "research/agent-focus/context-rot/guidance.md",
          guidance_text(load_when=None))
    catalog = rs.get_guidance()
    assert catalog["topics"] == []
    assert "load-when" in catalog["refused"][0]["reason"]
    assert rs.get_guidance("context-rot")["kind"] == "refused"


def test_duplicate_topic_is_conflict_without_content(root):
    write(root, "research/agent-focus/context-rot/guidance.md",
          guidance_text(body="Secret A"))
    write(root, "research/human-focus/context-rot/guidance.md",
          guidance_text(pillar="human-focus", body="Secret B"))
    out = rs.get_guidance("context-rot")
    assert out["kind"] == "conflict"
    assert "Secret" not in str(out)


def test_guidance_never_reads_the_index(root):
    # D-32: the files are the only source. A stale or fabricated INDEX.md
    # row must change nothing.
    write(root, "research/INDEX.md",
          "| phantom-topic | Always | `phantom/guidance.md` |\n")
    write(root, "research/agent-focus/context-rot/guidance.md", guidance_text())
    out = rs.get_guidance()
    assert [t["topic"] for t in out["topics"]] == ["context-rot"]
    assert rs.get_guidance("phantom-topic")["kind"] == "no_guidance"


# --- check_docs ---------------------------------------------------------

# --- Wire declarations (D-13 constraint 5, D-18 constraint 6) ----------

def read_tools():
    import asyncio

    return asyncio.run(rs.build_server().list_tools())


def test_every_read_tool_declares_itself_read_only():
    """A client must be able to tell these six from the three write verbs
    without reading the source."""
    tools = read_tools()
    assert len(tools) == 6
    for tool in tools:
        assert tool.annotations is not None, f"{tool.name} declares no annotations"
        assert tool.annotations.read_only_hint is True, tool.name
        assert tool.annotations.destructive_hint is False, tool.name


def test_a_required_query_may_not_be_empty(root):
    for tool in read_tools():
        for name, spec in tool.input_schema["properties"].items():
            if name in tool.input_schema.get("required", []):
                assert spec.get("minLength") == 1, f"{tool.name}.{name}"


def test_check_docs_clean_tree(root):
    """A clean corpus inside git passes, and C5 stays silent because it
    actually ran."""
    write(root, "docs/decisions/D-90-test.md", record_text())
    for args in (
        ["init", "-q", "-b", "master"], ["add", "-A"],
        ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "seed"],
    ):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    out = rs.check_docs()
    assert out["kind"] == "check"
    assert out["ok"] is True
    assert out["failures"] == []


def test_check_docs_says_when_c5_could_not_run(root):
    """Outside git there is no prior state, so C5 cannot run. It reports
    that rather than passing in silence, and the other checks still run."""
    write(root, "docs/decisions/D-90-test.md", record_text())
    out = rs.check_docs()
    assert out["ok"] is False
    assert len(out["failures"]) == 1
    assert out["failures"][0].startswith("C5 ")
    assert "did not run" in out["failures"][0]


def test_check_docs_reports_seeded_defect(root):
    write(root, "docs/decisions/D-90-a.md", record_text())
    write(root, "docs/decisions/D-90-b.md", record_text())
    out = rs.check_docs()
    assert out["ok"] is False
    assert any(f.startswith("C1") for f in out["failures"])


# --- the handshake (PLAN-0018 phase 1) ---------------------------------

def handshake(server):
    """The `serverInfo` a client is given by `initialize`."""
    return initialize(server).server_info


def sentences(text: str) -> list[str]:
    """The sentences of a plain-text paragraph: each ends at a stop
    followed by a space or the end."""
    return re.findall(r"[^.!?]+[.!?](?=\s|$)", text)


def initialize(server):
    """The whole `initialize` answer a client is given, over the SDK's
    in-memory streams: what the stdio transport sends, reached the way a
    client reaches it rather than read off the server object."""
    import asyncio

    import anyio
    from mcp.client.session import ClientSession
    from mcp.shared.memory import create_client_server_memory_streams

    low = server._lowlevel_server

    async def go():
        async with create_client_server_memory_streams() as (client_end, server_end):
            async with anyio.create_task_group() as tasks:
                tasks.start_soon(
                    low.run, server_end[0], server_end[1],
                    low.create_initialization_options())
                async with ClientSession(*client_end) as session:
                    result = await session.initialize()
                tasks.cancel_scope.cancel()
        return result

    return asyncio.run(go())


def test_the_handshake_says_when_to_call_the_read_tools():
    # PLAN-0026 phase 5: two or three sentences, sent at session start,
    # naming every read tool.
    said = initialize(rs.build_server()).instructions
    assert said == rs.INSTRUCTIONS
    assert 2 <= len(sentences(said)) <= 3, said
    for tool in rs.READ_TOOLS:
        assert tool.__name__ in said


def test_the_read_instructions_keep_the_route_maps_archive_rule():
    """PLAN-0026 phase 6 review (O-2): the start-up sentences give rule 2
    as the route map the mount writes gives it, `explicitly` included, so
    they state no looser rule (phase 5 prescription 1)."""
    from radialrig import mount as mnt

    rule = "only when the task explicitly asks about history"
    seed = mnt._seed_bytes(mnt.SEED_SECTION_SOURCE).decode("utf-8")
    assert rule in " ".join(seed.split())
    assert rule in rs.INSTRUCTIONS


def test_every_read_tool_asks_to_load_at_session_start():
    # PLAN-0026 phase 5 and SPEC-2: the mark rides on the wire, on all
    # six tools.
    import asyncio

    tools = asyncio.run(rs.build_server().list_tools())
    assert len(tools) == 6
    for tool in tools:
        assert tool.model_dump(by_alias=True)["_meta"] == {
            "anthropic/alwaysLoad": True}, tool.name


def test_the_handshake_names_the_installed_engine():
    # BUG-0013: an unversioned server tells a client nothing about which
    # engine answers. The version is the installed package's, read
    # through the one function every surface reads (Invariant 4).
    from radialrig import mount as mnt

    info = handshake(rs.build_server())
    assert info.name == "radialrig"
    assert info.version == mnt.installed_version()


# --- get_dependencies (PLAN-0030, SPEC-2 s6) ----------------------------


def test_get_dependencies_direct_transitive_diamond_and_frontmatter(root, monkeypatch):
    monkeypatch.setattr(rs, "TODAY", dt.date(2026, 12, 3))
    write(root, "docs/decisions/D-01-base.md", record_text("D-01", "Base rule"))
    write(
        root, "docs/decisions/D-02-mid.md",
        record_text("D-02", "Mid rule", depends_on="D-01"),
    )
    # Diamond: D-03 depends on D-01 both directly and through D-02.
    write(
        root, "docs/decisions/D-03-diamond.md",
        record_text("D-03", "Diamond rule", depends_on="D-01, D-02"),
    )
    write(
        root, "docs/decisions/D-04-leaf.md",
        record_text("D-04", "Leaf rule", depends_on="D-02"),
    )

    out, _ = served("get_dependencies", id="D-01")
    assert out["kind"] == "dependencies"
    assert out["id"] == "D-01"
    assert out["title"] == "Base rule"
    assert out["status"] == "in-force"
    assert out["path"] == "docs/decisions/D-01-base.md"
    assert out["frontmatter"]["owner"] == "tester"
    assert out["frontmatter"]["depends-on"] == "none"
    assert out["depends_on"] == []
    assert out["dependents"] == [
        {"id": "D-02", "title": "Mid rule", "path": "docs/decisions/D-02-mid.md", "direct": True},
        {"id": "D-03", "title": "Diamond rule", "path": "docs/decisions/D-03-diamond.md", "direct": True},
        {"id": "D-04", "title": "Leaf rule", "path": "docs/decisions/D-04-leaf.md", "direct": False},
    ]
    assert out["next_archive_path"] == "docs/archive/D-01-history-2026-12.md"


def test_get_dependencies_handles_cycles_and_excludes_self(root, monkeypatch):
    monkeypatch.setattr(rs, "TODAY", dt.date(2026, 12, 3))
    write(root, "docs/decisions/D-01-a.md", record_text("D-01", "A", depends_on="D-02"))
    write(root, "docs/decisions/D-02-b.md", record_text("D-02", "B", depends_on="D-01"))

    out = rs.get_dependencies("D-01")
    assert out["kind"] == "dependencies"
    assert [d["id"] for d in out["dependents"]] == ["D-02"]
    assert out["dependents"][0]["direct"] is True


def test_get_dependencies_excludes_archive_and_draft_records(root, monkeypatch):
    monkeypatch.setattr(rs, "TODAY", dt.date(2026, 12, 3))
    write(
        root, "docs/archive/D-00-old.md",
        record_text("D-00", "Archived secret title", status="archived"),
    )
    write(
        root, "docs/decisions/D-05-draft.md",
        record_text("D-05", "Draft secret", status="draft"),
    )
    write(
        root, "docs/decisions/D-01-live.md",
        record_text("D-01", "Live", depends_on="D-00, D-05, D-99"),
    )
    # Zombie archive file (mislabeled in-force under docs/archive/) must not appear.
    write(
        root, "docs/archive/D-02-zombie.md",
        record_text("D-02", "Zombie", status="in-force", depends_on="D-01"),
    )
    write(
        root, "docs/decisions/D-06-draft-dep.md",
        record_text("D-06", "Draft dep", status="draft", depends_on="D-01"),
    )
    write(
        root, "docs/plans/PLAN-0010-done.md",
        record_text("PLAN-0010", "Done plan", status="completed", rtype="plan", depends_on="D-01"),
    )

    out = rs.get_dependencies("D-01")
    assert out["kind"] == "dependencies"
    assert out["depends_on"] == [
        {"id": "D-00", "title": "", "path": "", "status": "missing"},
        {"id": "D-05", "title": "", "path": "", "status": "missing"},
        {"id": "D-99", "title": "", "path": "", "status": "missing"},
    ]
    assert out["dependents"] == []
    assert rs.get_dependencies("D-00") == {"kind": "no_ruling", "query": "D-00"}
    assert rs.get_dependencies("D-02") == {"kind": "no_ruling", "query": "D-02"}


def test_get_dependencies_completed_plan_target_and_dependency(root, monkeypatch):
    monkeypatch.setattr(rs, "TODAY", dt.date(2026, 12, 3))
    write(
        root, "docs/plans/PLAN-0008-done.md",
        record_text("PLAN-0008", "Closed plan", status="completed", rtype="plan"),
    )
    write(
        root, "docs/decisions/D-39-live.md",
        record_text("D-39", "Depends on closed plan", depends_on="PLAN-0008"),
    )

    plan_out = rs.get_dependencies("PLAN-0008")
    assert plan_out["kind"] == "dependencies"
    assert plan_out["status"] == "completed"
    assert plan_out["next_archive_path"] == ""
    assert [d["id"] for d in plan_out["dependents"]] == ["D-39"]

    dec_out = rs.get_dependencies("D-39")
    assert dec_out["depends_on"] == [
        {
            "id": "PLAN-0008",
            "title": "Closed plan",
            "path": "docs/plans/PLAN-0008-done.md",
            "status": "completed",
        }
    ]


def test_get_dependencies_normalizes_lowercase_id_query(root, monkeypatch):
    monkeypatch.setattr(rs, "TODAY", dt.date(2026, 12, 3))
    write(root, "docs/decisions/D-01-base.md", record_text("D-01", "Base"))
    write(root, "docs/decisions/D-02-dep.md", record_text("D-02", "Dep", depends_on="D-01"))

    out = rs.get_dependencies("d-01")
    assert out["kind"] == "dependencies"
    assert out["id"] == "D-01"
    assert [d["id"] for d in out["dependents"]] == ["D-02"]
    assert out["next_archive_path"] == "docs/archive/D-01-history-2026-12.md"


def test_get_dependencies_scope_disambiguates_target_but_keeps_dependents_unscoped(root, monkeypatch):
    monkeypatch.setattr(rs, "TODAY", dt.date(2026, 12, 3))
    write(root, "docs/decisions/D-01-alpha.md", record_text("D-01", "Alpha", scope="alpha"))
    write(root, "docs/decisions/D-01-beta.md", record_text("D-01", "Beta", scope="beta"))
    write(
        root, "docs/decisions/D-02-other.md",
        record_text("D-02", "Other scope dep", scope="gamma", depends_on="D-01"),
    )

    conflict = rs.get_dependencies("D-01")
    assert conflict["kind"] == "conflict"
    assert "frontmatter" not in conflict
    assert "dependents" not in conflict

    scoped = rs.get_dependencies("D-01", scope="alpha")
    assert scoped["kind"] == "dependencies"
    assert scoped["path"] == "docs/decisions/D-01-alpha.md"
    # Unscoped dependents keeps exact parity with amend_ruling.
    assert [d["id"] for d in scoped["dependents"]] == ["D-02"]


def test_get_dependencies_reports_conflicts_on_target_and_depends_on(root, monkeypatch):
    monkeypatch.setattr(rs, "TODAY", dt.date(2026, 12, 3))
    write(root, "docs/decisions/D-10-a.md", record_text("D-10", "Dup A"))
    write(root, "docs/decisions/D-10-b.md", record_text("D-10", "Dup B"))
    write(root, "docs/decisions/D-11-bad.md", record_text("D-11", "Bad", replaced_by="D-12"))
    write(
        root, "docs/decisions/D-01-user.md",
        record_text("D-01", "User", depends_on="D-10, D-11"),
    )

    assert rs.get_dependencies("D-10")["kind"] == "conflict"
    assert rs.get_dependencies("D-11")["kind"] == "conflict"
    out = rs.get_dependencies("D-01")
    assert out["kind"] == "dependencies"
    assert out["depends_on"] == [
        {"id": "D-10", "title": "", "path": "", "status": "conflict"},
        {"id": "D-11", "title": "", "path": "", "status": "conflict"},
    ]


def test_get_dependencies_next_archive_path_letters_and_exhaustion(root, monkeypatch):
    monkeypatch.setattr(rs, "TODAY", dt.date(2026, 12, 3))
    write(root, "docs/decisions/D-01-base.md", record_text("D-01", "Base"))

    assert rs.get_dependencies("D-01")["next_archive_path"] == "docs/archive/D-01-history-2026-12.md"

    write(root, "docs/archive/D-01-history-2026-12.md", "taken\n")
    assert rs.get_dependencies("D-01")["next_archive_path"] == "docs/archive/D-01-history-2026-12-b.md"

    write(root, "docs/archive/D-01-history-2026-12-b.md", "taken\n")
    assert rs.get_dependencies("D-01")["next_archive_path"] == "docs/archive/D-01-history-2026-12-c.md"

    for ch in "cdefghijklmnopqrstuvwxyz":
        write(root, f"docs/archive/D-01-history-2026-12-{ch}.md", "taken\n")
    assert rs.get_dependencies("D-01")["next_archive_path"] == ""


def test_get_dependencies_rejects_whitespace_and_never_guesses_substring(root):
    write(root, "docs/decisions/D-01-base.md", record_text("D-01", "Unique phrase"))

    assert rs.get_dependencies("   ")["kind"] == "error"
    assert rs.get_dependencies("Unique phrase") == {"kind": "no_ruling", "query": "Unique phrase"}


def test_get_dependencies_matches_amend_ruling_chain_on_live_corpus(monkeypatch):
    from radialrig import authoring_server as asrv

    repo_root = Path(__file__).resolve().parents[3]
    monkeypatch.setattr(rs, "ROOT", repo_root)
    monkeypatch.setattr(asrv, "ROOT", repo_root)
    monkeypatch.setattr(rs, "_snapshot_key", None)

    for rid in ("D-13", "D-18", "SPEC-2"):
        out = rs.get_dependencies(rid)
        assert out["kind"] == "dependencies"
        expected = sorted(asrv._dependents(rid) - {out["path"]})
        actual = [d["path"] for d in out["dependents"]]
        assert actual == expected, rid

    # Live corpus diamond: D-26 depends on D-13 both directly and through SPEC-2.
    d13 = rs.get_dependencies("D-13")
    d26 = next(d for d in d13["dependents"] if d["id"] == "D-26")
    assert d26["direct"] is True

    # Live corpus completed plan dependency: D-39 depends on completed PLAN-0008.
    # The public export carries no plans, so there the same key is missing
    # (found by the 0.1.28 practice export).
    d39 = rs.get_dependencies("D-39")
    plan8 = next(d for d in d39["depends_on"] if d["id"] == "PLAN-0008")
    has_plans = (repo_root / "docs" / "plans").is_dir()
    assert plan8["status"] == ("completed" if has_plans else "missing")

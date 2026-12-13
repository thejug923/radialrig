"""PLAN-0034 phase 1: Antigravity's command line reads the same tools.

`agy` reads a project's servers from `.agents/mcp_config.json`, in the
shape `.mcp.json` has plus a per-server `tools` object, and loads at
session start every tool marked `"eager": true`. The mount writes that
file as a second row of its server-file table and keeps it as it keeps
`.mcp.json`: created whole or spliced in as one region, held where the
project registered a key itself, taken back out on unmount, added on
upgrade to a mount made before it, and claimed on adopt. The read
server's entry there marks every read tool eager; a test pins that list
to what the read server serves. An owner who switched capture off in
`.mcp.json` gets the read entry alone, now and on every later upgrade
(D-35 commitment 6). `.agents/` is shared with the skills kit: unmount
removes it only when the mount made it and nothing else is left there.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from radialrig import adopt as ad
from radialrig import authoring_server as aus
from radialrig import cli, report
from radialrig import mount as mnt
from radialrig import retrieval_server as rs
from radialrig import skills as sk
from radialrig.tests.test_mount import MOUNT_DAY, tree
from radialrig.tests.test_skills import INSTALL_DAY, SKILL
from radialrig.tests.test_unmount import crlf, marks
from radialrig.tests.test_upgrade import (  # noqa: F401 - next_release is a fixture
    UPGRADE_DAY,
    codes,
    forget,
    next_release,
    record,
    verbs,
)

AGY = ".agents/mcp_config.json"
# A project's own Antigravity file: a server of its own, indented four.
OURS = (
    b'{\n    "mcpServers": {\n        "other": {\n'
    b'            "command": "other-server"\n        }\n    }\n}\n'
)


def servers(root: Path, rel: str = AGY) -> dict:
    return json.loads((root / rel).read_text(encoding="utf-8"))["mcpServers"]


def entry_of(result, rel: str = AGY):
    return next(f for f in result.files if f.path == rel)


def own_file(project: Path, data: bytes = OURS) -> Path:
    (project / ".agents").mkdir(exist_ok=True)
    (project / AGY).write_bytes(data)
    return project / AGY


def switch_capture_off(project: Path) -> None:
    """The documented opt-out: the write server's entry taken out of
    `.mcp.json`, every other byte left."""
    path = project / mnt.MCP_REL
    loaded = json.loads(path.read_text(encoding="utf-8"))
    del loaded["mcpServers"][mnt.WRITE_SERVER_KEY]
    path.write_text(json.dumps(loaded, indent=2) + "\n", encoding="utf-8")


def older_mount(project: Path) -> None:
    """A mount as a release before this file wrote it: everything else
    as mounted, no `.agents/mcp_config.json` and no record of it."""
    mnt.mount(project, today=MOUNT_DAY)
    forget(project, AGY)
    (project / AGY).unlink()
    (project / ".agents").rmdir()
    path = project / mnt.MANIFEST_REL
    body = json.loads(path.read_text(encoding="utf-8"))
    body["dirs"] = [d for d in body["dirs"] if d != ".agents"]
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")


# --- the eager list -------------------------------------------------------

def test_the_eager_list_is_the_read_servers_tools_and_no_write_verb():
    served = {t.name for t in asyncio.run(rs.build_server().list_tools())}
    verbs_served = {t.name for t in asyncio.run(aus.build_server().list_tools())}
    assert mnt.EAGER_TOOLS == tuple(tool.__name__ for tool in rs.READ_TOOLS)
    assert set(mnt.EAGER_TOOLS) == served
    assert len(mnt.EAGER_TOOLS) == len(served) == 6
    assert not set(mnt.EAGER_TOOLS) & verbs_served


def test_the_read_entry_marks_every_read_tool_eager_and_the_write_entry_is_plain():
    entries = mnt.SERVER_FILES[AGY].entries()
    assert list(entries) == [mnt.SERVER_KEY, mnt.WRITE_SERVER_KEY]
    read = entries[mnt.SERVER_KEY]
    assert read == {
        "command": mnt.SERVER_COMMAND, "args": [],
        "tools": {name: {"eager": True} for name in mnt.EAGER_TOOLS},
    }
    assert list(read["tools"]) == list(mnt.EAGER_TOOLS)
    assert entries[mnt.WRITE_SERVER_KEY] == mnt._write_mcp_entry()
    # The `.mcp.json` row carries today's entries, untouched.
    assert mnt.SERVER_FILES[mnt.MCP_REL].entries() == mnt._mcp_entries()


# --- the mount --------------------------------------------------------------

def test_a_bare_host_gets_the_file_whole_with_the_eager_list(project):
    result = mnt.mount(project, today=MOUNT_DAY)
    data = (project / AGY).read_bytes()
    assert data == mnt._fresh_mcp_bytes(mnt._antigravity_entries())
    assert servers(project) == mnt._antigravity_entries()
    assert b"\r\n" not in data
    entry = entry_of(result)
    assert (entry.mode, entry.file_created, entry.written) == (mnt.MERGED, True, True)
    assert entry.keys == (f"mcpServers.{mnt.SERVER_KEY}", f"mcpServers.{mnt.WRITE_SERVER_KEY}")
    assert entry.entries == mnt._antigravity_entries()
    assert "omitted" not in entry.as_json()
    assert ".agents" in mnt.read_manifest(project)["dirs"]
    shown = {d.path: (d.verb, d.code) for d in result.dispositions()}
    assert shown[AGY] == (mnt.CREATED, mnt.MOUNT_CREATED)


def test_a_bare_mount_unmounts_to_nothing(project):
    before = tree(project)
    mnt.mount(project, today=MOUNT_DAY)
    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.REMOVED, mnt.REMOVED_FILE)
    assert marks(done)[".agents/"] == (mnt.REMOVED, mnt.REMOVED_DIR)
    assert done.complete
    assert tree(project) == before


def test_a_host_file_gains_one_region_and_unmount_gives_its_bytes_back(project):
    own_file(project)
    before = tree(project)
    result = mnt.mount(project, today=MOUNT_DAY)
    after = (project / AGY).read_bytes()
    entry = entry_of(result)
    assert entry.file_created is False
    assert entry.pre_mount_sha256 == mnt._sha256(OURS)
    # One region, and every byte outside it is the project's own.
    region = entry.insert.encode("utf-8")
    assert after.count(region) == 1
    assert after.replace(region, b"", 1) == OURS
    found = servers(project)
    assert found["other"] == {"command": "other-server"}
    assert {k: found[k] for k in mnt.SERVER_FILES[AGY].entries()} == mnt._antigravity_entries()
    shown = {d.path: (d.verb, d.code) for d in result.dispositions()}
    assert shown[AGY] == (mnt.MERGED, mnt.MOUNT_MERGED)
    # The project's own folder is never the mount's.
    assert ".agents" not in mnt.read_manifest(project)["dirs"]

    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.RESTORED, mnt.RESTORED_PREMOUNT)
    assert done.complete
    assert tree(project) == before


def test_a_crlf_checkout_of_the_host_file_still_restores(project):
    own_file(project)
    mnt.mount(project, today=MOUNT_DAY)
    crlf(project, [AGY])
    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.RESTORED, mnt.RESTORED_PREMOUNT)
    assert (project / AGY).read_bytes() == OURS


def test_a_host_file_already_holding_radialrig_keeps_it_as_its_own(project):
    held = (b'{\n  "mcpServers": {\n'
            b'    "radialrig": {"command": "our-read", "args": []}\n  }\n}\n')
    own_file(project, held)
    before = tree(project)
    result = mnt.mount(project, today=MOUNT_DAY)
    entry = entry_of(result)
    assert entry.keys == (f"mcpServers.{mnt.WRITE_SERVER_KEY}",)
    assert entry.held == (mnt.SERVER_KEY,)
    assert entry.entries == {mnt.WRITE_SERVER_KEY: mnt._write_mcp_entry()}
    shown = {d.path: (d.verb, d.code) for d in result.dispositions()}
    assert shown[AGY] == (mnt.MERGED, mnt.MOUNT_MERGED_PARTIAL)
    assert servers(project)[mnt.SERVER_KEY] == {"command": "our-read", "args": []}

    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.RESTORED, mnt.RESTORED_PREMOUNT)
    assert tree(project) == before


def test_a_host_file_holding_both_keys_is_not_touched_or_claimed(project):
    both = (b'{"mcpServers": {"radialrig": {"command": "a"}, '
            b'"radialrig-write": {"command": "b"}}}\n')
    own_file(project, both)
    result = mnt.mount(project, today=MOUNT_DAY)
    entry = entry_of(result)
    assert entry.written is False and entry.keys == ()
    shown = {d.path: (d.verb, d.code) for d in result.dispositions()}
    assert shown[AGY] == (mnt.CURRENT, mnt.MOUNT_MCP_HOST_OWNED)
    assert (project / AGY).read_bytes() == both
    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.LEFT, mnt.LEFT_MCP_HOST_OWNED)
    assert (project / AGY).read_bytes() == both


@pytest.mark.parametrize("standing", [
    b"not json at all\n",
    b'["a list"]\n',
    b'{"mcpServers": []}\n',
], ids=["not-json", "not-an-object", "servers-not-an-object"])
def test_a_file_the_mount_cannot_merge_into_refuses_the_whole_mount(project, standing):
    own_file(project, standing)
    before = tree(project)
    with pytest.raises(mnt.MountConflict) as caught:
        mnt.mount(project, today=MOUNT_DAY)
    assert caught.value.conflicts == (AGY,)
    assert tree(project) == before
    assert report.conflict_reason(AGY) == f"this project's {AGY} does not parse as a JSON object"


def test_a_project_edit_beside_the_region_is_excised_around(project):
    mnt.mount(project, today=MOUNT_DAY)
    path = project / AGY
    loaded = json.loads(path.read_text(encoding="utf-8"))
    loaded["mcpServers"]["mine"] = {"command": "mine"}
    path.write_text(json.dumps(loaded, indent=2) + "\n", encoding="utf-8")
    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.LEFT, mnt.LEFT_MCP_RESERIALIZED)
    assert servers(project) == {"mine": {"command": "mine"}}


# --- upgrade ------------------------------------------------------------------

def test_upgrade_adds_the_file_to_an_older_mount_and_a_second_upgrade_is_current(
    project, next_release,
):
    older_mount(project)
    mcp_before = (project / mnt.MCP_REL).read_bytes()
    next_release()

    plan = mnt.upgrade(project, today=UPGRADE_DAY)
    assert verbs(plan)[AGY] == mnt.CREATED
    assert codes(plan)[AGY] == mnt.UPGRADE_NEW_WRITTEN
    assert plan.applied >= 1
    assert (project / AGY).read_bytes() == mnt._fresh_mcp_bytes(mnt._antigravity_entries())
    assert (project / mnt.MCP_REL).read_bytes() == mcp_before
    entry = record(project, AGY)
    assert (entry["mode"], entry["file_created"]) == (mnt.MERGED, True)
    assert entry["entries"] == mnt._antigravity_entries()
    assert "omitted" not in entry
    assert ".agents" in mnt.read_manifest(project)["dirs"]

    before = tree(project)
    again = mnt.upgrade(project, today=UPGRADE_DAY)
    assert set(verbs(again).values()) == {mnt.CURRENT}
    assert again.writes == ()
    assert tree(project) == before

    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.REMOVED, mnt.REMOVED_FILE)
    assert not (project / ".agents").exists()


def test_upgrade_splices_into_the_projects_own_file_as_one_region(project, next_release):
    older_mount(project)
    own_file(project)
    next_release()

    plan = mnt.upgrade(project, today=UPGRADE_DAY)
    assert verbs(plan)[AGY] == mnt.MERGED
    assert codes(plan)[AGY] == mnt.UPGRADE_NEW_WRITTEN
    assert plan.applied >= 1
    entry = record(project, AGY)
    assert entry["file_created"] is False
    assert entry["pre_mount_sha256"] == mnt._sha256(OURS)
    after = (project / AGY).read_bytes()
    assert after.replace(entry["insert"].encode("utf-8"), b"", 1) == OURS
    # The project's own folder joins no record.
    assert ".agents" not in mnt.read_manifest(project)["dirs"]

    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.RESTORED, mnt.RESTORED_PREMOUNT)
    assert (project / AGY).read_bytes() == OURS


def test_upgrade_with_capture_switched_off_writes_the_read_entry_alone(
    project, next_release,
):
    older_mount(project)
    switch_capture_off(project)
    next_release()

    plan = mnt.upgrade(project, today=UPGRADE_DAY)
    assert codes(plan)[AGY] == mnt.UPGRADE_NEW_WRITTEN
    read_only = {mnt.SERVER_KEY: mnt._antigravity_entries()[mnt.SERVER_KEY]}
    assert servers(project) == read_only
    assert mnt.WRITE_SERVER_KEY not in servers(project, mnt.MCP_REL)
    entry = record(project, AGY)
    assert entry["entries"] == read_only
    assert entry["keys"] == [f"mcpServers.{mnt.SERVER_KEY}"]
    assert entry["omitted"] == [mnt.WRITE_SERVER_KEY]

    # A second upgrade adds nothing back.
    before = tree(project)
    again = mnt.upgrade(project, today=UPGRADE_DAY)
    assert again.writes == ()
    assert verbs(again)[AGY] == mnt.CURRENT
    assert tree(project) == before

    # Nor does one after the owner turns capture back on in `.mcp.json`:
    # the choice was recorded with the file, and upgrade restores no
    # entry an owner left out.
    path = project / mnt.MCP_REL
    loaded = json.loads(path.read_text(encoding="utf-8"))
    loaded["mcpServers"][mnt.WRITE_SERVER_KEY] = mnt._write_mcp_entry()
    path.write_text(json.dumps(loaded, indent=2) + "\n", encoding="utf-8")
    mnt.upgrade(project, today=UPGRADE_DAY)
    assert servers(project) == read_only

    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.REMOVED, mnt.REMOVED_FILE)


def test_a_fresh_mount_then_capture_off_keeps_the_write_entry_out_on_upgrade(
    project, next_release,
):
    # The owner removes the write entry from the new file itself, after a
    # mount that wrote both: the record carries both, and upgrade reads
    # the absent one as the owner's removal, as it does for `.mcp.json`.
    mnt.mount(project, today=MOUNT_DAY)
    path = project / AGY
    loaded = json.loads(path.read_text(encoding="utf-8"))
    del loaded["mcpServers"][mnt.WRITE_SERVER_KEY]
    path.write_text(json.dumps(loaded, indent=2) + "\n", encoding="utf-8")
    edited = path.read_bytes()
    next_release()
    plan = mnt.upgrade(project, today=UPGRADE_DAY)
    assert (verbs(plan)[AGY], codes(plan)[AGY]) == (mnt.CURRENT, mnt.UPGRADE_ENTRY_REMOVED)
    assert path.read_bytes() == edited


def test_upgrade_leaves_a_file_that_cannot_take_the_entries(project, next_release, capsys):
    older_mount(project)
    broken = own_file(project, b'{"mcpServers": "not an object"}\n')
    next_release()

    assert cli.main(["upgrade", str(project)]) == 5
    out = capsys.readouterr().out
    assert mnt.REASONS[mnt.UPGRADE_NEW_ENTRIES_LEFT] in out
    assert broken.read_bytes() == b'{"mcpServers": "not an object"}\n'
    with pytest.raises(StopIteration):
        record(project, AGY)


def test_upgrade_leaves_a_file_already_holding_every_key(project, next_release):
    older_mount(project)
    both = (b'{"mcpServers": {"radialrig": {"command": "a"}, '
            b'"radialrig-write": {"command": "b"}}}\n')
    own_file(project, both)
    next_release()
    plan = mnt.upgrade(project, today=UPGRADE_DAY)
    assert (verbs(plan)[AGY], codes(plan)[AGY]) == (mnt.CURRENT, mnt.MOUNT_MCP_HOST_OWNED)
    assert (project / AGY).read_bytes() == both
    with pytest.raises(StopIteration):
        record(project, AGY)


def test_an_unedited_entry_moves_when_the_eager_list_changes(
    project, next_release, monkeypatch,
):
    mnt.mount(project, today=MOUNT_DAY)
    next_release()
    monkeypatch.setattr(mnt, "EAGER_TOOLS", mnt.EAGER_TOOLS[:-1])
    plan = mnt.upgrade(project, today=UPGRADE_DAY)
    assert (verbs(plan)[AGY], codes(plan)[AGY]) == (mnt.UPDATED, mnt.UPGRADE_ENTRY_APPLIED)
    assert servers(project) == mnt._antigravity_entries()
    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.REMOVED, mnt.REMOVED_FILE)


# --- adopt ----------------------------------------------------------------------

def test_adopt_claims_a_pristine_file_and_unmount_then_removes_it(project):
    mnt.mount(project, today=MOUNT_DAY)
    (project / mnt.MANIFEST_REL).unlink()
    plan = ad.adopt(project)
    row = next(d for d in plan.dispositions if d.path == AGY)
    assert (row.verb, row.code) == (mnt.CURRENT, mnt.ADOPT_MCP_SEED_ENTRY)
    entry = entry_of(plan)
    assert entry.entries == mnt._antigravity_entries()
    assert entry.file_created is True
    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.REMOVED, mnt.REMOVED_FILE)


def test_adopt_keeps_a_changed_entry_as_the_projects_own(project):
    mnt.mount(project, today=MOUNT_DAY)
    (project / mnt.MANIFEST_REL).unlink()
    path = project / AGY
    loaded = json.loads(path.read_text(encoding="utf-8"))
    loaded["mcpServers"][mnt.SERVER_KEY]["tools"] = {}
    path.write_text(json.dumps(loaded, indent=2) + "\n", encoding="utf-8")
    plan = ad.adopt(project)
    row = next(d for d in plan.dispositions if d.path == AGY)
    assert (row.verb, row.code) == (mnt.LEFT, mnt.ADOPT_MCP_PROJECT)
    kept = path.read_bytes()
    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.LEFT, mnt.LEFT_MCP_HOST_OWNED)
    assert path.read_bytes() == kept


def test_adopt_of_a_read_only_file_with_capture_off_keeps_capture_off(
    project, next_release,
):
    older_mount(project)
    switch_capture_off(project)
    next_release()
    mnt.upgrade(project, today=UPGRADE_DAY)
    (project / mnt.MANIFEST_REL).unlink()

    plan = ad.adopt(project)
    entry = entry_of(plan)
    assert entry.omitted == (mnt.WRITE_SERVER_KEY,)
    upgraded = mnt.upgrade(project, today=UPGRADE_DAY)
    assert mnt.WRITE_SERVER_KEY not in servers(project)
    assert verbs(upgraded)[AGY] == mnt.CURRENT


# --- .agents/ is shared with the skills kit --------------------------------------

def test_skills_installed_after_the_mount_keep_the_folder_on_unmount(project):
    mnt.mount(project, today=MOUNT_DAY)
    codex = sk.harness_for("codex")
    sk.add(project, SKILL, harness=codex, today=INSTALL_DAY)
    skill_file = project / codex.skills / SKILL / "SKILL.md"
    kept = skill_file.read_bytes()

    done = mnt.unmount(project)
    assert marks(done)[AGY] == (mnt.REMOVED, mnt.REMOVED_FILE)
    assert marks(done)[".agents/"][0] == mnt.LEFT
    assert marks(done)[".agents/"][1] == mnt.LEFT_DIR_OCCUPIED
    assert skill_file.read_bytes() == kept
    assert (project / codex.record).is_file()


def test_a_skill_removed_first_leaves_the_folder_to_the_mounts_unmount(project):
    before = tree(project)
    mnt.mount(project, today=MOUNT_DAY)
    codex = sk.harness_for("codex")
    sk.add(project, SKILL, harness=codex, today=INSTALL_DAY)
    sk.remove(project, SKILL, harness=codex)
    assert (project / AGY).is_file()
    done = mnt.unmount(project)
    assert marks(done)[".agents/"] == (mnt.REMOVED, mnt.REMOVED_DIR)
    assert tree(project) == before


def test_skills_installed_before_the_mount_keep_their_folder(project):
    codex = sk.harness_for("codex")
    sk.add(project, SKILL, harness=codex, today=INSTALL_DAY)
    before = tree(project)
    mnt.mount(project, today=MOUNT_DAY)
    assert ".agents" not in mnt.read_manifest(project)["dirs"]
    done = mnt.unmount(project)
    assert ".agents/" not in marks(done)
    assert tree(project) == before


def test_a_projects_own_agents_folder_is_never_removed(project):
    (project / ".agents").mkdir()
    before = tree(project)
    mnt.mount(project, today=MOUNT_DAY)
    done = mnt.unmount(project)
    assert ".agents/" not in marks(done)
    assert (project / ".agents").is_dir()
    assert tree(project) == before

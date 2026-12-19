"""Tests for `radialrig connect` and `unconnect` — PLAN-0007 Phase 2.

Run:  uv run --no-sync --with pytest pytest src/radialrig/tests/test_connect.py -q

Two oracles run here. The first is the round trip: connect then unconnect
leaves the client's settings file byte-identical, over a table of the
shapes a real settings file arrives in. The second is the refusal matrix:
a connect never overwrites an entry it did not write, and it is
all-or-nothing across every copy — writing the visible copy and refusing
the hidden one would leave the two disagreeing.

Nothing here may reach this machine's own client. The autouse fixture
below removes the two environment variables discovery reads, so a test
that forgets to inject finds nothing and errors rather than editing a
real configuration.
"""

from __future__ import annotations

import ast
import datetime as dt
import itertools
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from radialrig import cli
from radialrig import connect as cn
from radialrig import mount as mnt
from radialrig import report
from radialrig import roster as ro
from radialrig import setup_web
from radialrig.tests.helpers import (  # noqa: F401 - helpers, by name
    unset,
)
from radialrig.tests.test_mount import (  # noqa: F401 - helpers, by name
    MOUNT_DAY,
    _make_project,
    tree,
)

CONNECT_DAY = dt.date(2026, 8, 19)
CLIENT = cn.DEFAULT_CLIENT

# The package family the Store build uses, restated rather than read from
# the table it is used to check. The glob step in the table is what this
# fixture pins: a rename of the family must cost no code change.
STORE_FAMILY = "AnthropicClaude_1a2b3c4d5e6f"

# The roster's environment variable on the platform this suite runs on,
# read from the table itself so every fixture serves whichever row the
# machine serves (PLAN-0009 Phase 2 prescription 5). The first source is
# the one a fixture sets: the later sources are that row's fallbacks,
# and the table test in test_roster.py pins their order.
def store_row() -> ro.Store:
    """The `STORES` row serving the platform this suite runs on."""
    for store in ro.STORES:
        if sys.platform.startswith(store.platform):
            return store
    raise RuntimeError("no STORES row serves this platform")


STORE_VAR = store_row().sources[0].var


def clear_store_env(monkeypatch) -> None:
    """No roster path on any platform: every store variable removed."""
    unset(monkeypatch, *(source.var for store in ro.STORES for source in store.sources))


# The shapes a settings file arrives in. The `no-servers` row is the
# shape this machine's own configuration is in.
CONFIG_HOSTS = {
    "indent2": b'{\n  "mcpServers": {\n    "other": {"command": "x", "args": []}\n  }\n}\n',
    "indent4": b'{\n    "mcpServers": {\n        "other": {"command": "x"}\n    }\n}\n',
    "tabs": b'{\n\t"mcpServers": {\n\t\t"other": {"command": "x"}\n\t}\n}\n',
    "crlf": b'{\r\n  "mcpServers": {\r\n    "other": {"command": "x"}\r\n  }\r\n}\r\n',
    "empty-root": b"{}\n",
    "no-servers": b'{\n  "theme": "dark",\n  "locale": "en-GB"\n}\n',
    "empty-servers": b'{\n  "mcpServers": {}\n}\n',
    "one-sibling": b'{\n  "mcpServers": {\n    "another": {"command": "y", "args": []}\n  }\n}\n',
    "trailing-newline-absent": b'{\n  "mcpServers": {\n    "other": {"command": "x"}\n  }\n}',
}


# --- fixtures ---------------------------------------------------------

@pytest.fixture(autouse=True)
def no_real_client(monkeypatch):
    """Belt and braces: discovery can never reach the real user profile."""
    unset(monkeypatch, "APPDATA", "LOCALAPPDATA", "HOME")


def test_no_real_client_leaves_the_profile_variables_absent():
    """Absent, not pointed at an empty folder as conftest.py leaves them."""
    assert "APPDATA" not in os.environ
    assert "LOCALAPPDATA" not in os.environ
    assert "HOME" not in os.environ


@pytest.fixture()
def command(tmp_path, monkeypatch) -> Path:
    """Stand-in console scripts, so no test reads the command path.

    One per server, under the names the package installs, so the two
    entries a connect writes carry two different commands the way real
    ones do. Answers the read script's path, as it always did.
    """
    scripts = tmp_path / "bin"
    scripts.mkdir(parents=True, exist_ok=True)
    for name in (cn.READ_COMMAND, cn.WRITE_COMMAND):
        (scripts / f"{name}.exe").write_bytes(b"")
    monkeypatch.setattr(cn, "_which", lambda name: str(scripts / f"{name}.exe"))
    return scripts / f"{cn.READ_COMMAND}.exe"


def fake_client(tmp_path: Path, *, store: bool = False) -> dict:
    """The directories a client install leaves, and the env to find them.

    The mapping also carries this platform's roster variable, pointed at
    the same base, so the roster a verb keeps as a side entry lands
    under the fixture on every platform the `STORES` table serves.
    """
    roaming = tmp_path / "profile" / "Roaming"
    (roaming / "Claude").mkdir(parents=True, exist_ok=True)
    env = {"APPDATA": str(roaming)}
    env.setdefault(STORE_VAR, str(roaming))
    if store:
        local = tmp_path / "profile" / "Local"
        store_dir(local).mkdir(parents=True, exist_ok=True)
        env["LOCALAPPDATA"] = str(local)
    return env


def store_dir(local: Path) -> Path:
    return local / "Packages" / STORE_FAMILY / "LocalCache" / "Roaming" / "Claude"


def roaming_config(env: dict) -> Path:
    return Path(env["APPDATA"]) / "Claude" / "claude_desktop_config.json"


def store_config(env: dict) -> Path:
    return store_dir(Path(env["LOCALAPPDATA"])) / "claude_desktop_config.json"


@pytest.fixture()
def env(tmp_path, monkeypatch) -> dict:
    """One fake client, injected both ways: as a mapping for the engine's
    `env=` seam and into os.environ for the command surface, which passes
    no mapping of its own."""
    mapping = fake_client(tmp_path)
    for name, value in mapping.items():
        monkeypatch.setenv(name, value)
    return mapping


@pytest.fixture()
def both(tmp_path, monkeypatch) -> dict:
    """The same, with the Store build's hidden second copy."""
    mapping = fake_client(tmp_path, store=True)
    for name, value in mapping.items():
        monkeypatch.setenv(name, value)
    return mapping


def marks(plan) -> dict[str, tuple[str, str]]:
    return {d.path: (d.verb, d.code) for d in plan.dispositions}


def record_of(project: Path) -> dict:
    return json.loads(cn.record_path(project).read_text(encoding="utf-8"))


def rewrite_record(project: Path, body: dict) -> None:
    cn.record_path(project).write_bytes(mnt._dump_manifest(body))


def servers(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["mcpServers"]


def run(capsys, *argv) -> tuple[int, str, str]:
    code = cli.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


# --- the lifecycle -----------------------------------------------------

def test_dry_run_and_run_agree(project, env, command):
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    before = config.read_bytes()

    planned = cn.connect_plan(project, env=env, today=CONNECT_DAY)
    assert config.read_bytes() == before, "the rehearsal wrote something"
    assert not cn.record_path(project).exists()

    real = cn.connect(project, env=env, today=CONNECT_DAY)
    assert marks(planned) == marks(real)
    assert planned.key == real.key
    assert planned.entry == real.entry
    assert config.read_bytes() != before


@pytest.mark.parametrize("name", sorted(CONFIG_HOSTS))
def test_the_round_trip_is_byte_identical(project, env, command, name):
    config = roaming_config(env)
    original = CONFIG_HOSTS[name]
    config.write_bytes(original)

    result = cn.connect(project, env=env, today=CONNECT_DAY)
    assert config.read_bytes() != original
    assert result.key in servers(config)

    plan = cn.unconnect(project, env=env)
    assert plan.complete is True
    assert config.read_bytes() == original
    assert not cn.record_path(project).exists()


def test_a_flipped_settings_file_restores_the_pre_connect_bytes(project, env, command):
    # BUG-0011, review 2026-09-05: a checkout that rewrote the file's
    # endings after the connect. The region is found in the flipped
    # form, and "restored" writes the bytes the record hashes.
    config = roaming_config(env)
    original = CONFIG_HOSTS["indent2"]
    config.write_bytes(original)
    cn.connect(project, env=env, today=CONNECT_DAY)
    config.write_bytes(config.read_bytes().replace(b"\n", b"\r\n"))

    plan = cn.unconnect(project, env=env)
    assert plan.complete is True
    assert mnt.CONNECT_RESTORED in {d.code for d in plan.dispositions}
    assert config.read_bytes() == original


def test_a_flipped_settings_file_edited_elsewhere_keeps_its_crs(project, env, command):
    # The same checkout, then an edit of the project's own outside the
    # region: the region alone comes out, every other byte stays.
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    flipped = config.read_bytes().replace(b"\n", b"\r\n")
    config.write_bytes(flipped.replace(b'"command": "x"', b'"command": "y"', 1))

    plan = cn.unconnect(project, env=env)
    assert mnt.CONNECT_EXCISED_REGION in {d.code for d in plan.dispositions}
    assert config.read_bytes() == CONFIG_HOSTS["indent2"].replace(
        b"\n", b"\r\n").replace(b'"command": "x"', b'"command": "y"', 1)


SHARED_STARTS = {
    "empty-servers": CONFIG_HOSTS["empty-servers"],
    "one-line": b'{"mcpServers": {}}\n',
    "no-servers": CONFIG_HOSTS["no-servers"],
    "crlf": b'{\r\n  "mcpServers": {}\r\n}\r\n',
}


@pytest.mark.parametrize("order", [
    order for n in (2, 3) for order in itertools.permutations(range(n))
], ids=lambda order: "-".join(str(i + 1) for i in order))
@pytest.mark.parametrize("start", sorted(SHARED_STARTS))
def test_projects_sharing_one_settings_file_disconnect_in_any_order(
    tmp_path, env, command, start, order,
):
    # BUG-0027: projects connected in turn to a file with no other
    # server, then disconnected. Each later connect lands ahead of the
    # earlier ones, ending in a comma; cutting out an earlier project's
    # entries left that comma before the closing brace, and the file
    # stopped parsing. Every disconnect, in every order, must leave a
    # file that parses and holds exactly the entries still connected,
    # and must cut its own entries out rather than rewrite the file.
    config = roaming_config(env)
    config.write_bytes(SHARED_STARTS[start])
    projects = [_make_project(tmp_path / f"p{i + 1}") for i in range(len(order))]
    keys = {}
    for project in projects:
        keys[project] = set(cn.connect(project, env=env, today=CONNECT_DAY).entries)

    still = list(projects)
    for i in order:
        plan = cn.unconnect(projects[i], env=env)
        still.remove(projects[i])
        cut = {
            (mnt.RESTORED, mnt.CONNECT_RESTORED),
            (mnt.EXCISED, mnt.CONNECT_EXCISED_REGION),
        }
        if start == "no-servers":
            # The first connect creates the object and later ones land
            # inside it, splitting its region, so an earlier project's
            # disconnect rewrites the file. That keeps it valid and is
            # not BUG-0027; the note records it.
            cut.add((mnt.LEFT, mnt.CONNECT_RESERIALIZED))
        assert marks(plan)[config.as_posix()] in cut
        loaded = json.loads(config.read_text(encoding="utf-8"))
        # The object a connect created goes with the last of its entries.
        assert set(loaded.get("mcpServers", {})) == set().union(
            *(keys[p] for p in still))
        assert {k: v for k, v in loaded.items() if k != "mcpServers"} == {
            k: v for k, v in json.loads(SHARED_STARTS[start]).items()
            if k != "mcpServers"
        }
    if start != "no-servers" or list(order) == sorted(order, reverse=True):
        # Once every project has gone, the file is back to its bytes from
        # before the first connect. Last in, first out always was.
        assert config.read_bytes() == SHARED_STARTS[start]


def test_a_copy_of_a_region_elsewhere_in_the_file_is_never_cut(tmp_path, env, command):
    # Review of BUG-0027's fix: the lookup for a region that lost its
    # comma must not cut the same text from somewhere else. Here the
    # active entries were respaced and a copy sits in another object;
    # the disconnect takes the entries out by name and keeps the copy.
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["empty-servers"])
    first, second = (_make_project(tmp_path / name) for name in ("p1", "p2"))
    cn.connect(first, env=env, today=CONNECT_DAY)
    keys = set(cn.connect(second, env=env, today=CONNECT_DAY).entries)
    region = cn._record_copies(record_of(second))[0]["insert"]
    text = config.read_text(encoding="utf-8")
    assert text.count(region) == 1
    respaced = region.replace('"command": "', '"command":"')
    text = text.replace(region, respaced).replace(
        '{\n  "mcpServers"',
        '{\n  "backup": {' + region[:-1] + '\n  },\n  "mcpServers"', 1)
    config.write_text(text, encoding="utf-8")
    backup = json.loads(text)["backup"]

    plan = cn.unconnect(second, env=env)
    assert marks(plan)[config.as_posix()] == (mnt.LEFT, mnt.CONNECT_RESERIALIZED)
    loaded = json.loads(config.read_text(encoding="utf-8"))
    assert loaded["backup"] == backup
    assert not keys & set(loaded["mcpServers"])
    assert len(loaded["mcpServers"]) == 2


def test_a_file_without_an_mcp_servers_key_gets_the_object_inserted(
    project, env, command,
):
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["no-servers"])
    result = cn.connect(project, env=env, today=CONNECT_DAY)

    after = config.read_bytes()
    # Every preference key the client wrote survives byte for byte: the
    # region is inserted, nothing is re-serialized.
    assert b'"theme": "dark"' in after
    assert b'"locale": "en-GB"' in after
    loaded = json.loads(after.decode("utf-8"))
    assert loaded == {
        "theme": "dark", "locale": "en-GB",
        "mcpServers": result.entries,
    }
    # Both servers, read first, under keys that share the client's prefix.
    assert list(result.entries) == [result.key, result.key + cn.WRITE_KEY_SUFFIX]
    assert result.entries[result.key] == result.entry
    assert marks(result)[config.as_posix()] == (mnt.MERGED, mnt.CONNECT_MERGED)


def test_a_changed_file_exits_5(project, env, command, capsys):
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    result = cn.connect(project, env=env, today=CONNECT_DAY)
    config.write_bytes(config.read_bytes() + b"trailing bytes the client added")

    code, out, _ = run(capsys, "unconnect", CLIENT, str(project))
    assert code == 5
    assert report.CONNECT_LEFT_TAIL in out
    # The head's counts are files, not entries: the entry came out of
    # this file, and the file still counts as left because the client's
    # own edit stays. The excised row states the removal itself.
    assert "0 settings file(s) reversed, 1 left." in out
    after = config.read_bytes()
    assert result.key not in json.loads(
        after.decode("utf-8").replace("trailing bytes the client added", "")
    )["mcpServers"]
    assert after.endswith(b"trailing bytes the client added")
    assert not cn.record_path(project).exists()


def test_a_reformatted_file_takes_the_structural_path(project, env, command):
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    result = cn.connect(project, env=env, today=CONNECT_DAY)
    loaded = json.loads(config.read_text(encoding="utf-8"))
    loaded["other-top-level"] = {"kept": True}
    config.write_bytes((json.dumps(loaded, indent=8) + "\n").encode("utf-8"))

    plan = cn.unconnect(project, env=env)
    assert marks(plan)[config.as_posix()] == (mnt.LEFT, mnt.CONNECT_RESERIALIZED)
    assert plan.complete is False
    after = json.loads(config.read_text(encoding="utf-8"))
    assert result.key not in after["mcpServers"]
    assert after["mcpServers"]["other"] == {"command": "x", "args": []}
    assert after["other-top-level"] == {"kept": True}


def test_both_store_copies_are_written(project, both, command):
    visible = roaming_config(both)
    hidden = store_config(both)
    visible.write_bytes(CONFIG_HOSTS["indent2"])
    hidden.write_bytes(CONFIG_HOSTS["empty-servers"])

    result = cn.connect(project, env=both, today=CONNECT_DAY)
    assert len(result.copies) == 2
    assert {plan.copy.label for plan in result.copies} == {"roaming", "store"}
    assert result.key in servers(visible)
    assert result.key in servers(hidden)
    assert len(record_of(project)["copies"]) == 2

    plan = cn.unconnect(project, env=both)
    assert plan.complete is True
    assert visible.read_bytes() == CONFIG_HOSTS["indent2"]
    assert hidden.read_bytes() == CONFIG_HOSTS["empty-servers"]


def test_a_re_connect_keeps_the_entry_it_already_wrote(project, both, command):
    """The mixed run: one copy still registered, one to write again.

    The record the second connect writes carries what the first one wrote
    for the copy that came back current. Without that the reversal has no
    way to remove an entry this kit put there, and it stays forever.
    """
    visible = roaming_config(both)
    hidden = store_config(both)
    visible.write_bytes(CONFIG_HOSTS["indent2"])
    hidden.write_bytes(CONFIG_HOSTS["empty-servers"])
    first = cn.connect(project, env=both, today=CONNECT_DAY)

    # The client rewrote its hidden copy and lost the entries there. The
    # visible copy is untouched, so the next connect sees one of each.
    loaded = json.loads(hidden.read_text(encoding="utf-8"))
    for key in first.keys:
        del loaded["mcpServers"][key]
    hidden.write_bytes((json.dumps(loaded, indent=2) + "\n").encode("utf-8"))

    second = cn.connect(project, env=both, today=CONNECT_DAY)
    assert {plan.copy.label: plan.disposition.verb for plan in second.copies} == {
        "roaming": mnt.CURRENT, "store": mnt.MERGED,
    }
    recorded = {item["label"]: item for item in record_of(project)["copies"]}
    assert recorded["roaming"]["written"] is True
    assert recorded["roaming"]["insert"], "the first connect's region was dropped"
    assert recorded["roaming"]["pre_connect_sha256"]

    plan = cn.unconnect(project, env=both)
    assert plan.complete is True
    assert visible.read_bytes() == CONFIG_HOSTS["indent2"]
    assert first.key not in servers(hidden)


def test_both_servers_are_registered_and_both_come_out(project, env, command):
    """PLAN-0012 phase 1: one connect, two entries, one region."""
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    result = cn.connect(project, env=env, today=CONNECT_DAY)

    write_key = result.key + cn.WRITE_KEY_SUFFIX
    assert result.keys == (result.key, write_key)
    on_disk = servers(config)
    assert on_disk[result.key]["command"].endswith(f"{cn.READ_COMMAND}.exe")
    assert on_disk[write_key]["command"].endswith(f"{cn.WRITE_COMMAND}.exe")
    assert on_disk[write_key]["env"] == on_disk[result.key]["env"]

    body = record_of(project)
    assert body["key"] == result.key
    assert body["entry"] == result.entry
    assert body["entries"] == result.entries
    region = body["copies"][0]["insert"]
    assert region.count(f'"{result.key}":') == 1
    assert region.count(f'"{write_key}":') == 1
    row = marks(result)[config.as_posix()]
    assert row == (mnt.MERGED, mnt.CONNECT_MERGED)

    plan = cn.unconnect(project, env=env)
    assert plan.keys == result.keys
    assert plan.complete is True
    assert config.read_bytes() == CONFIG_HOSTS["indent2"]


def test_a_record_from_before_the_write_server_still_reverses(project, env, command):
    """An older record names one key and one entry, and no `entries`."""
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    result = cn.connect(project, env=env, today=CONNECT_DAY)
    write_key = result.key + cn.WRITE_KEY_SUFFIX

    # The client reformatted its file and the region is gone; the record
    # is the old shape, so only the key it names comes out structurally.
    body = record_of(project)
    body.pop("entries")
    rewrite_record(project, body)
    loaded = json.loads(config.read_text(encoding="utf-8"))
    config.write_bytes((json.dumps(loaded, indent=8) + "\n").encode("utf-8"))

    plan = cn.unconnect(project, env=env)
    assert plan.keys == (result.key,)
    assert marks(plan)[config.as_posix()] == (mnt.LEFT, mnt.CONNECT_RESERIALIZED)
    after = servers(config)
    assert result.key not in after
    assert write_key in after


def test_a_copy_holding_one_of_the_two_keys_refuses(project, env, command, capsys):
    """The state a connect made before the write server was registered
    leaves. The remedy is the reversal that record still knows."""
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    result = cn.connect(project, env=env, today=CONNECT_DAY)
    loaded = json.loads(config.read_text(encoding="utf-8"))
    del loaded["mcpServers"][result.key + cn.WRITE_KEY_SUFFIX]
    config.write_bytes((json.dumps(loaded, indent=2) + "\n").encode("utf-8"))
    before = config.read_bytes()

    code, out, _ = run(capsys, "connect", CLIENT, str(project))
    assert code == 3
    assert mnt.REASONS[mnt.CONNECT_ENTRY_STALE] in out
    assert f"radialrig unconnect {CLIENT}" in out
    assert config.read_bytes() == before


def test_the_reports_name_both_keys(project, env, command, capsys):
    roaming_config(env).write_bytes(CONFIG_HOSTS["indent2"])
    code, out, _ = run(capsys, "connect", CLIENT, str(project))
    assert code == 0
    key = record_of(project)["key"]
    assert out.splitlines()[0] == (
        f"Registered {key} and {key}{cn.WRITE_KEY_SUFFIX} with "
        f"{cn.client_for(CLIENT).label}")
    code, out, _ = run(capsys, "unconnect", CLIENT, str(project))
    assert code == 0
    assert out.splitlines()[0].startswith("Removed the radialrig entries from")


def test_a_deleted_record_is_written_again(project, env, command, capsys):
    """A project copied without its `.radialrig/`, or one a reader wiped.

    The record is the only thing that can remove the entry, so the one
    state where re-running the command should rebuild it is the state
    where it does.
    """
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    first = cn.connect(project, env=env, today=CONNECT_DAY)
    settled = config.read_bytes()
    shutil.rmtree(project / ".radialrig")

    code, out, _ = run(capsys, "connect", CLIENT, str(project))
    assert code == 0, "a missing record is not nothing to do"
    assert cn.record_path(project).is_file()
    assert config.read_bytes() == settled, "the entry was already in place"
    assert mnt.REASONS[mnt.CONNECT_CURRENT] in out
    assert cn.CONNECT_REL in out, "the record row is not reported"

    # The adopted record claims no insert region and no earlier hash, so
    # the reversal takes the structural path and says so: exit 5.
    code, out, _ = run(capsys, "unconnect", CLIENT, str(project))
    assert code == 5
    assert first.key not in servers(config)
    assert not cn.record_path(project).exists()


def test_a_second_name_refuses_rather_than_orphaning_the_first(
    project, env, command, capsys,
):
    """`--scope` on a registered project would leave the first entry with
    no record able to remove it."""
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    first = cn.connect(project, env=env, scope="alpha", today=CONNECT_DAY)
    settled = config.read_bytes()

    code, out, _ = run(capsys, "connect", CLIENT, str(project), "--scope", "beta")
    assert code == 3
    assert mnt.REASONS[mnt.CONNECT_RECORD_OTHER_KEY] in out
    assert f"radialrig unconnect {CLIENT}" in out
    assert report.CONNECT_SCOPE_REMEDY not in out
    assert config.read_bytes() == settled
    assert set(servers(config)) == {"other", *first.keys}
    assert record_of(project)["key"] == first.key


def test_one_unreadable_copy_refuses_both(project, both, command):
    visible = roaming_config(both)
    hidden = store_config(both)
    visible.write_bytes(CONFIG_HOSTS["indent2"])
    hidden.write_bytes(b"{ this is not JSON any more\n")

    with pytest.raises(cn.ConnectRefused) as exc:
        cn.connect(project, env=both, today=CONNECT_DAY)
    codes = {d.code for d in exc.value.conflicts}
    assert codes == {mnt.CONNECT_UNPARSED}
    assert visible.read_bytes() == CONFIG_HOSTS["indent2"]
    assert not cn.record_path(project).exists()


def test_a_taken_key_refuses(project, env, command, capsys):
    config = roaming_config(env)
    key = cn.entry_key(cn.client_for(CLIENT), project.name)
    theirs = {"mcpServers": {key: {"command": "their-own-server"}}}
    config.write_bytes((json.dumps(theirs, indent=2) + "\n").encode("utf-8"))
    before = config.read_bytes()

    code, out, _ = run(capsys, "connect", CLIENT, str(project))
    assert code == 3
    assert report.connect_refusal_head(1) in out
    assert mnt.REASONS[mnt.CONNECT_KEY_HOST_OWNED] in out
    # This project carries no record, so the reversal has nothing to
    # reverse and is not offered: the name is what the reader can change.
    assert report.CONNECT_SCOPE_REMEDY in out
    assert "radialrig unconnect" not in out
    assert config.read_bytes() == before
    assert not cn.record_path(project).exists()


def test_the_refusal_remedy_names_one_command_per_case(project):
    """One command per case, never two. A project with a record reverses
    it; a project without one cannot — the reversal answers "not
    registered" there — and is offered the name instead."""
    def remedy(code: str) -> str:
        return report.connect_refusal_remedy(
            CLIENT, project, (mnt.Disposition("p", mnt.LEFT, code),))

    reversal = f'Run "radialrig unconnect {CLIENT} {project}" first, then this command.'
    assert remedy(mnt.CONNECT_ENTRY_STALE) == reversal
    assert remedy(mnt.CONNECT_RECORD_OTHER_KEY) == reversal
    assert remedy(mnt.CONNECT_KEY_HOST_OWNED) == report.CONNECT_SCOPE_REMEDY
    assert remedy(mnt.CONNECT_UNPARSED) == report.CONNECT_REPAIR_REMEDY


def test_a_stale_entry_refuses_and_names_the_reversal(
    project, env, tmp_path, monkeypatch, command, capsys,
):
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)

    # The installed command moved. The key is this project's own, and the
    # remedy is unconnect then connect rather than an update path.
    moved = tmp_path / "elsewhere" / "radialrig-read.exe"
    moved.parent.mkdir(parents=True, exist_ok=True)
    moved.write_bytes(b"")
    monkeypatch.setattr(cn, "_which", lambda name: str(moved))

    before = config.read_bytes()
    code, out, _ = run(capsys, "connect", CLIENT, str(project))
    assert code == 3
    assert report.connect_refusal_head(1) in out
    assert mnt.REASONS[mnt.CONNECT_ENTRY_STALE] in out
    assert f"radialrig unconnect {CLIENT}" in out
    assert report.CONNECT_SCOPE_REMEDY not in out
    assert config.read_bytes() == before


def test_a_second_connect_is_a_no_op(project, env, command, capsys):
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    assert run(capsys, "connect", CLIENT, str(project))[0] == 0
    settled = config.read_bytes()
    recorded = record_of(project)

    code, out, _ = run(capsys, "connect", CLIENT, str(project))
    assert code == 4
    assert report.CONNECT_CURRENT_TAIL in out
    # Nothing changed, so nothing needs restarting either.
    assert cn.client_for(CLIENT).restart not in out
    assert config.read_bytes() == settled
    # No second timestamp: a project that ran the command twice is not a
    # project that was registered twice.
    assert record_of(project) == recorded


def test_the_scope_comes_from_the_mount_record(project, env, command):
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])

    bare = cn.connect_plan(project, env=env, today=CONNECT_DAY)
    assert bare.key == f"radialrig-{project.name}"

    mnt.mount(project, scope="acme", today=MOUNT_DAY)
    mounted = cn.connect_plan(project, env=env, today=CONNECT_DAY)
    assert mounted.key == "radialrig-acme"

    told = cn.connect_plan(project, env=env, scope="other", today=CONNECT_DAY)
    assert told.key == "radialrig-other"


def test_an_unreadable_mount_record_stops_the_connect(project, env, command, capsys):
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    (project / ".radialrig").mkdir()
    (project / mnt.MANIFEST_REL).write_bytes(b"{ not json\n")
    before = config.read_bytes()

    code, out, err = run(capsys, "connect", CLIENT, str(project))
    assert code == 1
    assert out == ""
    assert mnt.MANIFEST_REL in err
    assert config.read_bytes() == before
    assert not cn.record_path(project).exists()


def test_the_entry_carries_the_full_command_path_and_the_project_root(
    project, env, command,
):
    roaming_config(env).write_bytes(CONFIG_HOSTS["indent2"])
    result = cn.connect(project, env=env, today=CONNECT_DAY)
    assert result.entry["command"] == str(command.resolve())
    assert Path(result.entry["command"]).is_absolute()
    assert result.entry["args"] == []
    assert result.entry["env"][cn.ROOT_ENV] == str(project.resolve())


def test_an_unresolvable_read_command_is_an_environment_error(
    project, env, tmp_path, monkeypatch, capsys,
):
    roaming_config(env).write_bytes(CONFIG_HOSTS["indent2"])
    before = roaming_config(env).read_bytes()
    monkeypatch.setattr(cn, "_which", lambda name: None)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "nowhere" / "python.exe"))
    monkeypatch.setattr(sys, "argv", [""])

    code, out, err = run(capsys, "connect", CLIENT, str(project))
    assert code == 1
    assert out == ""
    assert 'uv tool install "radialrig @ <the wheel address>"' in err
    # D-39 rule 2: the bare name installs whatever PyPI holds under it.
    assert "uv tool install radialrig" not in err
    # BUG-0010: the install replaces executables a running app holds.
    assert (
        "close the RadialRig app and any manage page before that install, "
        "they hold the executables it replaces"
    ) in err
    assert roaming_config(env).read_bytes() == before
    assert not cn.record_path(project).exists()


def test_no_client_on_this_machine_is_an_environment_error(
    project, tmp_path, command, capsys,
):
    # An empty profile: the variable resolves, and no client directory
    # stands under it.
    (tmp_path / "empty").mkdir()
    with pytest.raises(cn.ConnectError) as exc:
        cn.connect(project, env={"APPDATA": str(tmp_path / "empty")})
    assert str(exc.value) == report.CONNECT_NO_CLIENT

    code, out, err = run(capsys, "connect", CLIENT, str(project))
    assert code == 1
    assert out == ""
    assert "no settings file for this client" in err
    assert not cn.record_path(project).exists()


def test_discovery_reads_only_the_given_environment(tmp_path):
    mapping = fake_client(tmp_path, store=True)
    client = cn.client_for(CLIENT)
    found = cn.detect(client, env=mapping)
    assert {copy.label for copy in found} == {"roaming", "store"}
    for copy in found:
        assert tmp_path.resolve() in copy.path.parents
    # The Store row's one glob step: the package family is discovered,
    # never spelled.
    hidden = next(copy for copy in found if copy.label == "store")
    assert STORE_FAMILY in hidden.path.parts
    assert hidden.path == store_config(mapping).resolve()

    # No variable, nothing found; and a variable pointing at a profile
    # with no client directory finds nothing either.
    assert cn.detect(client, env={}) == ()
    (tmp_path / "bare").mkdir()
    assert cn.detect(client, env={"APPDATA": str(tmp_path / "bare")}) == ()


def test_the_config_location_round_trips_from_home(tmp_path, project, command):
    """PLAN-0009 Phase 2 prescription 2: the Linux client's one settings
    file, found from `HOME` under `.config/Claude`. Discovery is
    table-driven and carries no platform gate, so the row is asserted on
    every platform the suite runs: a copy is found only where the
    mapping names `HOME` and the parent directory exists.
    """
    home = tmp_path / "linux-profile"
    (home / ".config" / "Claude").mkdir(parents=True)
    mapping = {"HOME": str(home)}
    client = cn.client_for(CLIENT)

    found = cn.detect(client, env=mapping)
    assert [copy.label for copy in found] == ["config"]
    config = home / ".config" / "Claude" / "claude_desktop_config.json"
    assert found[0].path == config.resolve()

    # The round trip against that one copy: connect inserts the entry
    # and records the copy under its label, unconnect returns the file
    # to its pre-connect bytes.
    config.write_bytes(CONFIG_HOSTS["no-servers"])
    before = config.read_bytes()
    cn.connect(project, env=mapping, today=CONNECT_DAY)
    body = json.loads(config.read_text(encoding="utf-8"))
    assert any(key.startswith(client.key_prefix) for key in body["mcpServers"])
    record = record_of(project)
    assert [item["label"] for item in record["copies"]] == ["config"]
    cn.unconnect(project, env=mapping)
    assert config.read_bytes() == before

    # A bare home directory is a machine with no client: nothing found.
    bare = tmp_path / "bare-home"
    bare.mkdir()
    assert cn.detect(client, env={"HOME": str(bare)}) == ()


def test_the_record_holds_no_bytes_the_client_wrote(project, env, command):
    config = roaming_config(env)
    config.write_bytes((json.dumps({
        "theme": "HOSTSECRET",
        "mcpServers": {"other": {
            "command": "x", "args": [], "env": {"SOME_API_KEY": "HOSTSECRET"},
        }},
    }, indent=2) + "\n").encode("utf-8"))

    cn.connect(project, env=env, today=CONNECT_DAY)
    assert b"HOSTSECRET" not in cn.record_path(project).read_bytes()


# A path no location in the client table produces, as the other operating
# system spells one: each is another computer's on either of the two.
FOREIGN = (
    "C:/Users/someone/AppData/Roaming/Claude/claude_desktop_config.json",
    "/home/someone/.config/Claude/claude_desktop_config.json",
    "C:/Windows/System32/drivers/etc/hosts",
)


def made_elsewhere(project: Path, *paths) -> dict:
    """This project's record, naming other settings paths than its own."""
    body = record_of(project)
    body["copies"] = [{**body["copies"][0], "path": str(path)} for path in paths]
    rewrite_record(project, body)
    return body


@pytest.mark.parametrize("path", [*FOREIGN, None])
def test_nothing_is_done_at_a_path_outside_the_known_locations(
    project, env, command, capsys, tmp_path, path,
):
    """A record naming one was made on another computer. An unconnect takes
    the record out as a file, and neither this computer's settings nor
    whatever stands at the path is touched. The last case names a file
    that stands here and holds the very entries the record claims."""
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    settled = config.read_bytes()
    decoy = tmp_path / "another" / "Claude" / "claude_desktop_config.json"
    decoy.parent.mkdir(parents=True)
    decoy.write_bytes(settled)
    made_elsewhere(project, path or decoy.as_posix())
    assert not cn.is_connected(project)

    code, out, err = run(capsys, "unconnect", CLIENT, str(project), "--dry-run")
    assert (code, err) == (0, "")
    assert cn.record_path(project).is_file()
    code, out, err = run(capsys, "unconnect", CLIENT, str(project))
    assert (code, err) == (0, "")
    assert report.CONNECT_ELSEWHERE_TAIL in out
    assert cn.client_for(CLIENT).restart not in out, "nothing changed to restart for"
    assert config.read_bytes() == settled
    assert decoy.read_bytes() == settled
    assert not cn.record_path(project).exists()


def test_a_record_naming_one_known_path_and_one_other_is_another_computers(
    project, both, command,
):
    """One path this computer doesn't produce is enough: the record was
    not made here, so nothing it says is acted on."""
    roaming_config(both).write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=both, today=CONNECT_DAY)
    before = (roaming_config(both).read_bytes(), store_config(both).read_bytes())
    made_elsewhere(project, roaming_config(both).as_posix(), FOREIGN[0])
    plan = cn.unconnect(project, env=both)
    assert plan.elsewhere and plan.writes == () and plan.removals == ()
    assert (roaming_config(both).read_bytes(), store_config(both).read_bytes()) == before


def test_a_connect_replaces_a_record_another_computer_made(project, env, command):
    """Nothing the old record says travels into the new one: not its
    folder note, and not its ignore-file note, though the ignore file came
    along and stands."""
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    cn.unconnect(project, env=env)
    cn.connect(project, env=env, today=CONNECT_DAY)
    body = record_of(project)
    assert body["dir_created"] is True and body["ignore_created"] is True
    made_elsewhere(project, FOREIGN[0])
    config.write_bytes(CONFIG_HOSTS["indent2"])

    result = cn.connect(project, env=env, today=CONNECT_DAY)
    assert not result.current and not result.record_created
    body = record_of(project)
    assert [c["path"] for c in body["copies"]] == [config.as_posix()]
    assert body["dir_created"] is False and body["ignore_created"] is False
    assert set(body["entries"]) <= set(servers(config))
    assert cn.unconnect(project, env=env).complete
    assert config.read_bytes() == CONFIG_HOSTS["indent2"]
    assert cn.ignore_path(project).read_bytes() == cn.IGNORE_BYTES


def test_replacing_another_computers_record_writes_the_ignore_file_where_there_is_none(
    project, env, command,
):
    roaming_config(env).write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    made_elsewhere(project, FOREIGN[0])
    cn.ignore_path(project).unlink()
    roaming_config(env).write_bytes(CONFIG_HOSTS["indent2"])

    result = cn.connect(project, env=env, today=CONNECT_DAY)
    assert marks(result)[cn.IGNORE_REL] == (mnt.CREATED, mnt.CONNECT_IGNORE_WRITTEN)
    assert cn.ignore_path(project).read_bytes() == cn.IGNORE_BYTES
    assert record_of(project)["ignore_created"] is True


@pytest.mark.parametrize("claimed", [True, False])
def test_removing_another_computers_record_takes_the_ignore_file_it_claims(
    project, env, command, claimed,
):
    """The ignore file came along with the record that says a connect made
    it, so the two go together. One the record doesn't claim stays."""
    roaming_config(env).write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    made_elsewhere(project, FOREIGN[0])
    body = record_of(project)
    assert body["ignore_created"] is True
    body["ignore_created"] = claimed
    rewrite_record(project, body)

    plan = cn.unconnect(project, env=env)
    assert plan.elsewhere and plan.ignore_created is claimed
    assert cn.ignore_path(project).exists() is not claimed
    assert not cn.record_path(project).exists()


@pytest.mark.parametrize("linked", ["folder", "file"])
def test_settings_reached_through_a_link_are_this_computers_own(
    project, env, command, tmp_path, linked,
):
    """A settings folder or file that is itself a link, as a tool that
    keeps settings in git leaves them. The record names the file the link
    leads to, and it is still this computer's record: listed as connected,
    and an unconnect takes the entries back out."""
    config = roaming_config(env)
    kept = tmp_path / "dotfiles" / "Claude"
    kept.mkdir(parents=True)
    target = kept / config.name
    target.write_bytes(CONFIG_HOSTS["indent2"])
    link, leads_to = (config.parent, kept) if linked == "folder" else (config, target)
    if linked == "folder":
        link.rmdir()
    try:
        link.symlink_to(leads_to, target_is_directory=linked == "folder")
    except OSError as exc:
        pytest.skip(f"this machine makes no links: {exc}")

    cn.connect(project, env=env, today=CONNECT_DAY)
    assert [c["path"] for c in record_of(project)["copies"]] == [target.as_posix()]
    assert cn.is_connected(project)
    assert ro.verify(project).connected == CLIENT
    plan = cn.unconnect(project, env=env)
    assert not plan.elsewhere and plan.complete
    assert target.read_bytes() == CONFIG_HOSTS["indent2"]


# --- the ignore file a connect leaves beside its record ---------------

def test_a_connect_keeps_its_record_out_of_git_and_unconnect_takes_that_back(
    project, env, command,
):
    roaming_config(env).write_bytes(CONFIG_HOSTS["indent2"])
    subprocess.run(["git", "init", "-q", "."], cwd=project, check=True)
    mnt.mount(project, today=MOUNT_DAY)
    before = tree(project)
    planned = cn.connect_plan(project, env=env, today=CONNECT_DAY)
    assert not cn.ignore_path(project).exists()

    result = cn.connect(project, env=env, today=CONNECT_DAY)
    assert marks(result) == marks(planned)
    assert marks(result)[cn.IGNORE_REL] == (mnt.CREATED, mnt.CONNECT_IGNORE_WRITTEN)
    assert cn.ignore_path(project).read_bytes() == b"connect.json\n"
    listed = subprocess.run(
        ["git", "status", "--porcelain", "-uall", ".radialrig"], cwd=project,
        check=True, capture_output=True, text=True).stdout.splitlines()
    assert listed == ["?? .radialrig/.gitignore", "?? .radialrig/mount.json"]

    plan = cn.unconnect(project, env=env)
    assert marks(plan)[cn.IGNORE_REL] == (mnt.REMOVED, mnt.CONNECT_IGNORE_DROPPED)
    assert plan.complete and plan.removed == 1
    assert tree(project) == before


@pytest.mark.parametrize("theirs", [b"*\n", cn.IGNORE_BYTES])
def test_an_ignore_file_the_connect_did_not_make_stays(
    project, env, command, capsys, monkeypatch, tmp_path, theirs,
):
    """Neither written over nor taken out, the same bytes included, and
    the connect then says the git line as it did before."""
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    subprocess.run(["git", "init", "-q", "."], cwd=project, check=True)
    cn.ignore_path(project).parent.mkdir()
    cn.ignore_path(project).write_bytes(theirs)
    code, out, _ = run(capsys, "connect", CLIENT, str(project))
    assert code == 0 and report.CONNECT_GIT_LINE in out
    assert record_of(project)["ignore_created"] is False
    assert run(capsys, "unconnect", CLIENT, str(project))[0] == 0
    assert cn.ignore_path(project).read_bytes() == theirs


def test_an_ignore_file_changed_since_the_connect_stays(project, env, command, capsys):
    """And the report says it stayed, rather than that nothing was left."""
    roaming_config(env).write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    cn.ignore_path(project).write_bytes(cn.IGNORE_BYTES + b"notes.txt\n")
    plan = cn.unconnect_plan(project, env=env)
    assert cn.IGNORE_REL not in marks(plan) and plan.complete
    code, out, err = run(capsys, "unconnect", CLIENT, str(project))
    assert (code, err) == (0, "")
    assert report.CONNECT_CLEAN_TAIL not in out
    assert report.CONNECT_IGNORE_LEFT_TAIL in out
    assert cn.ignore_path(project).read_bytes() == cn.IGNORE_BYTES + b"notes.txt\n"
    assert not cn.record_path(project).exists()


def test_an_ignore_file_taken_out_since_the_connect_is_not_called_left(
    project, env, command, capsys,
):
    roaming_config(env).write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    cn.ignore_path(project).unlink()
    code, out, err = run(capsys, "unconnect", CLIENT, str(project))
    assert (code, err) == (0, "")
    assert report.CONNECT_CLEAN_TAIL in out


def test_a_record_rewritten_here_keeps_its_ignore_note(project, both, command):
    """A connect that finds a settings file its own record misses rewrites
    the record. The note goes with it, and a record from a release before
    the ignore file is given neither the note nor the file."""
    for config in (roaming_config(both), store_config(both)):
        config.write_bytes(CONFIG_HOSTS["indent2"])
    roaming = {k: v for k, v in both.items() if k != "LOCALAPPDATA"}
    for older in (False, True):
        cn.connect(project, env=roaming, today=CONNECT_DAY)
        if older:
            body = record_of(project)
            del body["ignore_created"]
            rewrite_record(project, body)
            cn.ignore_path(project).unlink()
        cn.connect(project, env=both, today=CONNECT_DAY)
        assert len(record_of(project)["copies"]) == 2
        assert record_of(project)["ignore_created"] is not older
        assert cn.ignore_path(project).exists() is not older
        cn.unconnect(project, env=both)
        assert not cn.ignore_path(project).exists()


def test_a_reversal_that_cannot_remove_the_ignore_file_names_what_changed(
    project, env, command, monkeypatch,
):
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    original = pathlib.Path.unlink

    def held(self, *args, **kwargs):
        if self == cn.ignore_path(project):
            raise OSError("held open")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "unlink", held)
    with pytest.raises(cn.WriteStopped) as caught:
        cn.unconnect(project, env=env)
    assert str(caught.value).startswith(f"file error at {cn.ignore_path(project)}")
    assert set(caught.value.left) == {str(config), str(cn.record_path(project))}


@pytest.mark.parametrize(("field", "named"), [
    ("key", "other"), ("key", ""), ("key", None), ("entries", "other"), ("entries", ""),
])
@pytest.mark.parametrize("verb", ["connect", "unconnect"])
def test_the_record_refuses_an_entry_key_radialrig_never_writes(
    project, env, command, capsys, field, named, verb,
):
    """Such a record would steer a removal at another server's entry, so
    neither verb acts on it: the settings file and the record stay as
    they are."""
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    body = record_of(project)
    if field == "key":
        body["key"] = named
    else:
        body["entries"][named] = {"command": "x", "args": []}
    rewrite_record(project, body)
    before = (config.read_bytes(), cn.record_path(project).read_bytes())

    code, out, err = run(capsys, verb, CLIENT, str(project))
    assert (code, out) == (1, "")
    assert f"names an entry key this build never writes: '{named}'" in err
    assert (config.read_bytes(), cn.record_path(project).read_bytes()) == before


def test_the_record_refuses_a_newer_schema(project, env, command, capsys):
    roaming_config(env).write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    body = record_of(project)
    body["schema"] = cn.CONNECT_SCHEMA + 1
    rewrite_record(project, body)

    code, out, err = run(capsys, "unconnect", CLIENT, str(project))
    assert code == 1
    assert out == ""
    assert "newer radialrig" in err
    assert cn.record_path(project).is_file()


def test_a_failed_write_leaves_both_copies_as_found(
    project, both, command, monkeypatch,
):
    visible = roaming_config(both)
    hidden = store_config(both)
    visible.write_bytes(CONFIG_HOSTS["indent2"])
    hidden.write_bytes(CONFIG_HOSTS["empty-servers"])
    before = (visible.read_bytes(), hidden.read_bytes())

    original = pathlib.Path.write_bytes
    seen: list[Path] = []

    def flaky(self, data):
        seen.append(self)
        if len(seen) == 2:
            raise OSError("the second copy would not open")
        return original(self, data)

    monkeypatch.setattr(pathlib.Path, "write_bytes", flaky)
    with pytest.raises(cn.WriteStopped):
        cn.connect(project, env=both, today=CONNECT_DAY)
    monkeypatch.undo()

    assert (visible.read_bytes(), hidden.read_bytes()) == before
    assert not cn.record_path(project).exists()


def test_a_created_settings_file_is_removed_on_unconnect(project, env, command):
    config = roaming_config(env)
    assert not config.exists()
    before = tree(project)

    result = cn.connect(project, env=env, today=CONNECT_DAY)
    assert marks(result)[config.as_posix()] == (mnt.CREATED, mnt.CONNECT_CREATED)
    assert config.is_file()
    assert servers(config) == result.entries

    plan = cn.unconnect(project, env=env)
    assert plan.complete is True
    assert not config.exists()
    assert config.parent.is_dir(), "the client's own directory is not this kit's"
    # The project is as it was: the record went, and so did the directory
    # the record's own write created.
    assert tree(project) == before


# --- a settings file RadialRig created, changed since (BUG-0028) ------

@pytest.mark.parametrize("order", [
    order for n in (2, 3) for order in itertools.permutations(range(n))
], ids=lambda order: "-".join(str(i + 1) for i in order))
def test_projects_sharing_a_created_file_disconnect_in_any_order(
    tmp_path, env, command, order,
):
    # The first connect creates the settings file and the others add to
    # it, so the file no longer reads as the one the first connect wrote.
    # Every disconnect takes its own project's entries out and leaves
    # every other project's, whichever goes first.
    config = roaming_config(env)
    assert not config.exists()
    projects = [_make_project(tmp_path / f"p{i + 1}") for i in range(len(order))]
    keys = {}
    for project in projects:
        keys[project] = set(cn.connect(project, env=env, today=CONNECT_DAY).entries)

    still = list(projects)
    for i in order:
        plan = cn.unconnect(projects[i], env=env)
        still.remove(projects[i])
        assert not cn.record_path(projects[i]).exists()
        held = servers(config) if config.is_file() else {}
        assert set(held) == set().union(*(keys[p] for p in still))
        assert marks(plan)[config.as_posix()] in {
            (mnt.RESTORED, mnt.CONNECT_RESTORED),
            (mnt.EXCISED, mnt.CONNECT_EXCISED_REGION),
            (mnt.REMOVED, mnt.REMOVED_FILE),
        }
    # Once the project whose connect made the file is the last to go and
    # the file reads as that connect left it, the file goes too. Any
    # other order leaves an object with no entry in it.
    if list(order) == sorted(order, reverse=True):
        assert not config.exists()
    elif config.is_file():
        assert json.loads(config.read_text(encoding="utf-8")) == {"mcpServers": {}}


@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_a_created_file_the_client_added_settings_to_keeps_them(
    project, env, command, capsys, newline,
):
    config = roaming_config(env)
    result = cn.connect(project, env=env, today=CONNECT_DAY)
    body = json.loads(config.read_text(encoding="utf-8"))
    settings = {"preferences": {"theme": "dark", "name": "é"}}
    text = json.dumps({**body, **settings}, indent=2, ensure_ascii=False)
    text = text.replace("\n", newline)
    config.write_bytes(text.encode("utf-8"))

    code, out, _ = run(capsys, "unconnect", CLIENT, str(project))
    after = config.read_bytes().decode("utf-8")
    assert json.loads(after) == {"mcpServers": {}, **settings}
    assert code == 5
    assert mnt.REASONS[mnt.CONNECT_EXCISED_REGION] in out
    # Nothing else in the file moved, its spacing and endings included.
    opening = '"mcpServers": {'
    head = text[:text.index(opening) + len(opening)]
    assert after == head + text[text.index(f'{newline}  }},{newline}  "preferences"'):]
    assert not cn.record_path(project).exists()
    assert result.key not in after


@pytest.mark.parametrize("place", ["before", "after"])
def test_a_created_file_the_person_added_a_server_to_keeps_it(
    project, env, command, place,
):
    config = roaming_config(env)
    result = cn.connect(project, env=env, today=CONNECT_DAY)
    other = {"other": {"command": "x", "args": ["--y"]}}
    held = {**other, **result.entries} if place == "before" else {**result.entries, **other}
    config.write_bytes(
        (json.dumps({"mcpServers": held}, indent=2) + "\n").encode("utf-8"))

    plan = cn.unconnect(project, env=env)
    assert json.loads(config.read_text(encoding="utf-8")) == {"mcpServers": other}
    assert marks(plan)[config.as_posix()] == {
        "before": (mnt.EXCISED, mnt.CONNECT_EXCISED_REGION),
        "after": (mnt.LEFT, mnt.CONNECT_RESERIALIZED),
    }[place]


def test_a_created_file_that_stopped_parsing_stays_as_it_is(project, env, command):
    config = roaming_config(env)
    cn.connect(project, env=env, today=CONNECT_DAY)
    broken = config.read_bytes().replace(
        b"\n  }\n}", b',\n    "other": {"command": "x"}\n  }\n')
    assert broken != config.read_bytes()
    config.write_bytes(broken)

    plan = cn.unconnect(project, env=env)
    assert marks(plan)[config.as_posix()] == (mnt.LEFT, mnt.CONNECT_UNPARSED_LEFT)
    assert config.read_bytes() == broken


def test_a_created_files_edited_entry_stays(project, env, command):
    # An entry the person edited is theirs to keep, so the disconnect
    # says so and writes nothing, as it does for a file it did not make.
    config = roaming_config(env)
    result = cn.connect(project, env=env, today=CONNECT_DAY)
    body = json.loads(config.read_text(encoding="utf-8"))
    body["mcpServers"][result.key]["env"]["EXTRA"] = "1"
    config.write_bytes((json.dumps(body, indent=2) + "\n").encode("utf-8"))
    edited = config.read_bytes()

    plan = cn.unconnect(project, env=env)
    assert marks(plan)[config.as_posix()] == (mnt.LEFT, mnt.CONNECT_ENTRY_CHANGED)
    assert config.read_bytes() == edited


# --- a record steers nothing this kit did not register (cli-connect-01) --

def test_a_record_naming_another_servers_region_removes_nothing(
    project, env, command,
):
    # The recorded insert is another server's entry and the file never
    # held a radialrig key: the region stays, whatever the record says.
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    host = b'{\n  "mcpServers": {\n    "github": {"command": "x", "args": []}\n  }\n}\n'
    config.write_bytes(host)
    body = record_of(project)
    body["copies"][0]["insert"] = '    "github": {"command": "x", "args": []}\n'
    rewrite_record(project, body)

    plan = cn.unconnect(project, env=env)
    assert marks(plan)[config.as_posix()] == (mnt.LEFT, mnt.CONNECT_RECORD_UNPROVEN)
    assert config.read_bytes() == host


def test_a_record_claiming_a_file_without_a_radialrig_key_removes_nothing(
    project, env, command,
):
    # `file_created` plus the digest of a plausible near-default file
    # would delete a settings file this kit never wrote.
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    plain = b'{\n  "mcpServers": {}\n}\n'
    config.write_bytes(plain)
    body = record_of(project)
    body["copies"][0]["file_created"] = True
    body["copies"][0]["sha256"] = mnt._sha256(plain)
    rewrite_record(project, body)

    plan = cn.unconnect(project, env=env)
    assert marks(plan)[config.as_posix()] == (mnt.LEFT, mnt.CONNECT_RECORD_UNPROVEN)
    assert config.read_bytes() == plain


def test_a_recorded_region_that_names_no_registered_key_removes_nothing(
    project, env, command,
):
    # The file does hold this kit's entries, but the recorded region is
    # a neighbour's: the excision would take the neighbour, not ours.
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    cn.connect(project, env=env, today=CONNECT_DAY)
    settled = config.read_bytes()
    body = record_of(project)
    body["copies"][0]["insert"] = '    "other": {"command": "x", "args": []}\n'
    rewrite_record(project, body)

    plan = cn.unconnect(project, env=env)
    assert marks(plan)[config.as_posix()] == (mnt.LEFT, mnt.CONNECT_RECORD_UNPROVEN)
    assert config.read_bytes() == settled
    assert "other" in servers(config)


# --- the vocabulary and the source rules -------------------------------

def test_every_connect_code_has_a_wording():
    """A code missing from REASONS renders as the bare code. This is the
    one trap the closed vocabulary has, stated once. The codes are read
    out of the source rather than trusted to a list, so a code declared
    and used is checked whether or not anyone remembered to list it."""
    source = Path(mnt.__file__).read_text(encoding="utf-8")
    declared = re.findall(r"^(CONNECT_[A-Z_]+)\s*=", source, re.M)
    assert declared
    for name in declared:
        code = getattr(mnt, name)
        assert code in mnt.REASONS, code
        text = mnt.reason_text(mnt.Disposition("p", mnt.LEFT, code, "mcpServers.k"))
        assert text != code, code
        assert "{" not in text, code


def test_a_code_with_no_wording_renders_as_the_bare_code():
    """The trap itself, pinned: the line still says something."""
    row = mnt.Disposition("p", mnt.LEFT, "NO_SUCH_CODE", "mcpServers.k")
    assert "NO_SUCH_CODE" not in mnt.REASONS
    assert mnt.reason_text(row) == "NO_SUCH_CODE"


def test_the_client_name_and_label_live_only_in_the_client_table():
    """D-34 rule 2: a second client costs one row, not one row plus a
    branch. The name and the label are data in that row; every module
    that shows them reads them from the table.

    Every string literal this module's code carries, docstrings aside: a
    literal is what a branch would compare against, and prose that names
    the first supported client is not one. The two renderers are read
    whole, because a constant naming the client would land there first.
    """
    client = cn.client_for(CLIENT)
    source = Path(cn.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    documents = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)):
            continue
        first = node.body[0] if node.body else None
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
            documents.add(id(first.value))
    naming = [
        node.value for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        and id(node) not in documents
        and (client.name in node.value or client.label in node.value)
    ]
    # The three fields of the one table row, and nothing else anywhere.
    assert sorted(naming) == sorted(
        [client.name, client.label, client.restart])
    for module in (report, setup_web):
        rendered = Path(module.__file__).read_text(encoding="utf-8")
        assert client.name not in rendered
        assert client.label not in rendered


def test_the_negative_names_every_client_the_table_carries(monkeypatch):
    """A project registered with no client says which it is not
    registered with: the one label today, and every label joined with
    "or" once the table grows (an outside tester, 2026-10-01)."""
    only = cn.client_for(CLIENT)
    assert cn.label_phrase() == only.label
    second = replace(only, name="second-client", label="Second App")
    third = replace(only, name="third-client", label="Third App")
    monkeypatch.setattr(cn, "CLIENTS", {only.name: only, second.name: second})
    assert cn.label_phrase() == f"{only.label} or Second App"
    monkeypatch.setattr(
        cn, "CLIENTS", {c.name: c for c in (only, second, third)})
    assert cn.label_phrase() == f"{only.label}, Second App or Third App"


def test_bare_connect_prints_usage(project, capsys):
    before = tree(project)
    for verb in ("connect", "unconnect"):
        code, out, err = run(capsys, verb)
        assert code == 0
        assert out == cli.USAGE
        assert err == ""
    assert tree(project) == before


def test_an_unknown_client_lists_the_clients(project, capsys):
    for verb in ("connect", "unconnect"):
        code, out, err = run(capsys, verb, "no-such-client", str(project))
        assert code == 1, verb
        assert out == ""
        assert "registers no client named 'no-such-client'" in err
        assert CLIENT in err


def test_an_unknown_client_says_each_line_of_its_report_on_stderr(project, capsys):
    """Each line of the report is its own line on stderr, under the
    prefix every stderr line carries, for a project and for an orphan."""
    want = "".join(f"radialrig: {line}\n" for line in
                   report.connect_unknown_client_report("no-such-client", cn.clients()))
    for argv in (["unconnect", "no-such-client", str(project)],
                 ["unconnect", "no-such-client", "--orphan", "x"]):
        assert run(capsys, *argv) == (cli.ERROR, "", want), argv


def test_an_unregistered_project_says_so(project, env, command, capsys):
    before = tree(project)
    code, out, err = run(capsys, "unconnect", CLIENT, str(project))
    assert code == 4
    assert err == ""
    assert report.CONNECT_NOT_CONNECTED in out
    assert tree(project) == before


def test_a_connect_that_finds_an_ignore_file_says_to_ignore_its_record(
    tmp_path, env, command, capsys, monkeypatch,
):
    """Issue #66: the record holds this computer's paths, so a connect
    keeps it out of git. Where it makes the ignore file itself there is
    nothing to say; where the project has one there already, the connect
    leaves it and says so, where there is git."""
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    plain = _make_project(tmp_path / "plain")
    tracked = _make_project(tmp_path / "tracked")
    subprocess.run(["git", "init", "-q", "."], cwd=tracked, check=True)
    said = "ignore .radialrig/connect.json"
    ignored = {root: (root / ".gitignore").read_bytes() for root in (plain, tracked)}
    for root, expected in ((plain, False), (tracked, True)):
        for args in (("--dry-run",), ()):
            code, out, _ = run(capsys, "connect", CLIENT, str(root), *args)
            assert code == 0
            assert said not in out
        assert run(capsys, "unconnect", CLIENT, str(root))[0] == 0
        (root / ".radialrig").mkdir()
        (root / ".radialrig" / ".gitignore").write_bytes(b"# ours\n")
        for args in (("--dry-run",), ()):
            code, out, _ = run(capsys, "connect", CLIENT, str(root), *args)
            assert code == 0
            assert (said in out) is expected
        # A second connect changes nothing and says only that.
        code, out, _ = run(capsys, "connect", CLIENT, str(root))
        assert said not in out
        assert (root / ".gitignore").read_bytes() == ignored[root]
        assert (root / ".radialrig" / ".gitignore").read_bytes() == b"# ours\n"


def test_the_restart_line_is_the_last_line_of_both_real_runs(
    project, env, command, capsys,
):
    """Prescription 6 for the connect, and the symmetric line for the
    reversal: a client still running keeps the removed server alive."""
    restart = cn.client_for(CLIENT).restart
    roaming_config(env).write_bytes(CONFIG_HOSTS["indent2"])

    code, out, _ = run(capsys, "connect", CLIENT, str(project), "--dry-run")
    assert code == 0
    # The report's own last line; the engine line ends every printed
    # report after it (PLAN-0018 phase 1).
    assert out.strip().splitlines()[-2] == report.DRY_RUN_TAIL
    assert out.strip().splitlines()[-1] == report.engine_line()
    # A rehearsal wrote nothing, so there is nothing to restart for.
    assert restart not in out

    code, out, _ = run(capsys, "connect", CLIENT, str(project))
    assert code == 0
    assert out.strip().splitlines()[-2] == restart
    assert out.strip().splitlines()[-1] == report.engine_line()

    code, out, _ = run(capsys, "unconnect", CLIENT, str(project))
    assert code == 0
    assert out.strip().splitlines()[-2] == restart
    assert out.strip().splitlines()[-1] == report.engine_line()
    # One settings file reversed to its pre-connect bytes. The record's
    # own row is not a settings file, and the head does not count it.
    assert "1 settings file(s) reversed, 0 left." in out


# --- PLAN-0017 phase 2 (cli-connect-02): the writer says what is left --

def test_a_write_that_stops_names_the_copy_not_put_back(
    project, both, command, monkeypatch,
):
    visible = roaming_config(both)
    hidden = store_config(both)
    visible.write_bytes(CONFIG_HOSTS["indent2"])
    hidden.write_bytes(CONFIG_HOSTS["empty-servers"])
    before = {visible: visible.read_bytes(), hidden: hidden.read_bytes()}

    original = pathlib.Path.write_bytes
    seen: list[Path] = []

    def flaky(self, data):
        seen.append(self)
        # The first copy lands; the second refuses; the restore of the
        # first refuses too.
        if len(seen) >= 2:
            raise PermissionError(13, "Permission denied", str(self))
        return original(self, data)

    monkeypatch.setattr(pathlib.Path, "write_bytes", flaky)
    with pytest.raises(cn.WriteStopped) as caught:
        cn.connect(project, env=both, today=CONNECT_DAY)
    monkeypatch.undo()

    exc = caught.value
    assert isinstance(exc, cn.ConnectError)
    landed = seen[0]
    assert exc.left == (str(landed),)
    assert str(exc).endswith(f"put back except: {landed}")
    assert "Permission denied" in str(exc)
    changed = {path for path in before if path.read_bytes() != before[path]}
    assert changed == {landed}
    assert not cn.record_path(project).exists()


# --- PLAN-0017 phase 7 (tests-05): the reversal is all-or-nothing too --

def test_a_failed_reversal_leaves_both_copies_and_the_record_as_found(
    project, both, command, monkeypatch,
):
    """`_restore_copies`, the writer behind `unconnect`, puts every copy
    back when one of them will not take its pre-connect bytes: the two
    copies never disagree, and the record still stands for both."""
    visible = roaming_config(both)
    hidden = store_config(both)
    visible.write_bytes(CONFIG_HOSTS["indent2"])
    hidden.write_bytes(CONFIG_HOSTS["empty-servers"])
    cn.connect(project, env=both, today=CONNECT_DAY)
    record = cn.record_path(project)
    before = (visible.read_bytes(), hidden.read_bytes(), record.read_bytes())
    assert before[0] != CONFIG_HOSTS["indent2"] and before[1] != CONFIG_HOSTS["empty-servers"]

    original = pathlib.Path.write_bytes
    seen: list[Path] = []

    def flaky(self, data):
        seen.append(self)
        if len(seen) == 2:
            raise OSError("the second copy would not open")
        return original(self, data)

    monkeypatch.setattr(pathlib.Path, "write_bytes", flaky)
    with pytest.raises(cn.WriteStopped) as caught:
        cn.unconnect(project, env=both)
    monkeypatch.setattr(pathlib.Path, "write_bytes", original)

    # Two forward writes, then the same two put back.
    assert set(seen[:2]) == {visible, hidden}
    assert seen == seen[:2] * 2
    assert caught.value.left == ()
    assert "the second copy would not open" in str(caught.value)
    assert (visible.read_bytes(), hidden.read_bytes(), record.read_bytes()) == before
    assert cn.is_connected(project)


def test_a_failed_removal_leaves_both_copies_and_the_record_as_found(
    project, both, command, monkeypatch,
):
    """The hidden copy was the connect's own file, so the reversal removes
    it rather than rewriting it. A removal the client holds open stops
    the reversal the same way: the visible copy's pre-connect bytes are
    put back, and the record stands."""
    visible = roaming_config(both)
    hidden = store_config(both)
    visible.write_bytes(CONFIG_HOSTS["indent2"])
    assert not hidden.exists()
    cn.connect(project, env=both, today=CONNECT_DAY)
    assert hidden.is_file()
    assert cn.unconnect_plan(project, env=both).removals == (hidden,)
    record = cn.record_path(project)
    before = (visible.read_bytes(), hidden.read_bytes(), record.read_bytes())

    original = pathlib.Path.unlink
    seen: list[Path] = []

    def held(self, *args, **kwargs):
        seen.append(self)
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(pathlib.Path, "unlink", held)
    with pytest.raises(cn.WriteStopped) as caught:
        cn.unconnect(project, env=both)
    monkeypatch.setattr(pathlib.Path, "unlink", original)

    assert seen == [hidden]
    assert caught.value.left == ()
    assert "Permission denied" in str(caught.value)
    assert (visible.read_bytes(), hidden.read_bytes(), record.read_bytes()) == before
    assert cn.is_connected(project)


# --- BUG-0018: an open client can undo the change ----------------------
# Claude Desktop keeps the settings it loaded and can write them back over
# a change made while it runs. While it runs it holds a lock file beside
# its settings file, so the kit looks there, not at program names: Claude
# Code's own program carries the same file name. The owner chose a
# warning, not a refusal (2026-09-27), so every run still writes and every
# exit code stands; only the last line changes.

def plant_lock(config: Path) -> Path:
    """What a running client leaves beside its settings file."""
    lock = config.parent / "lockfile"
    lock.write_bytes(b"")
    return lock


def test_a_lock_file_beside_a_settings_file_reads_as_running(tmp_path):
    client = cn.client_for(CLIENT)
    config = tmp_path / "Claude" / "claude_desktop_config.json"
    config.parent.mkdir()
    assert not cn.is_running(client, [config])
    plant_lock(config)
    assert cn.is_running(client, [config])
    assert not cn.is_running(client, []), "no settings file changes, so no warning"


def test_an_open_client_gets_a_warning_on_every_run_that_changes_its_settings(
    project, env, command, capsys,
):
    client = cn.client_for(CLIENT)
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    pristine = config.read_bytes()
    plant_lock(config)
    ahead = report.client_running_before(client)

    code, out, _ = run(capsys, "connect", CLIENT, str(project), "--dry-run")
    assert code == report.OK
    assert out.splitlines()[-3:-1] == [report.DRY_RUN_TAIL, ahead]
    assert config.read_bytes() == pristine

    code, out, _ = run(capsys, "connect", CLIENT, str(project))
    assert code == report.OK, "a warning, not a refusal"
    keys = tuple(record_of(project)["entries"])
    assert set(keys) <= set(servers(config))
    assert out.splitlines()[-2] == report.connect_running_after(client)
    assert client.restart not in out

    code, out, _ = run(capsys, "connect", CLIENT, str(project))
    assert code == report.NOOP
    assert ahead not in out
    assert report.connect_running_after(client) not in out

    code, out, _ = run(capsys, "unconnect", CLIENT, str(project), "--dry-run")
    assert code == report.OK
    assert out.splitlines()[-3:-1] == [report.DRY_RUN_TAIL, ahead]

    code, out, _ = run(capsys, "unconnect", CLIENT, str(project))
    assert code == report.OK
    assert config.read_bytes() == pristine
    assert out.splitlines()[-2] == report.unconnect_running_after(client, keys)
    # PLAN-0029 phase 1: the look for the entries comes after the reopen,
    # and the removal while it is quit again.
    assert out.splitlines()[-2] == (
        f"{client.label} is running and may put back what this removed. Fully quit "
        f"and reopen {client.label}, then check its settings file for "
        f"{' and '.join(keys)}. If they are back, fully quit it again, remove them, "
        "then reopen it.")
    assert client.restart not in out


def test_the_same_connect_again_recovers_an_undo(project, env, command, capsys):
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    pristine = config.read_bytes()
    lock = plant_lock(config)
    argv = ("connect", CLIENT, str(project), "--scope", "beta")
    assert run(capsys, *argv)[0] == report.OK

    # The open client writes its old settings back, then the reader quits it.
    config.write_bytes(pristine)
    lock.unlink()
    assert run(capsys, *argv)[0] == report.OK
    assert set(record_of(project)["entries"]) <= set(servers(config))


def test_the_unconnect_warning_names_every_entry_an_undo_puts_back(
    project, env, command, capsys,
):
    client = cn.client_for(CLIENT)
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    assert run(capsys, "connect", CLIENT, str(project))[0] == report.OK
    keys = tuple(record_of(project)["entries"])
    connected = config.read_bytes()
    lock = plant_lock(config)
    code, out, _ = run(capsys, "unconnect", CLIENT, str(project))
    assert code == report.OK
    sentence = out.splitlines()[-2]

    # The open client writes its old settings back, then the reader quits it.
    config.write_bytes(connected)
    lock.unlink()
    # Why the sentence does not say to run it again: the record went with
    # the first run, so a second one has nothing to reverse.
    assert run(capsys, "unconnect", CLIENT, str(project))[0] == report.NOOP
    back = tuple(key for key in servers(config) if key.startswith(client.key_prefix))
    assert set(back) == set(keys)
    assert sentence == report.unconnect_running_after(client, keys)


def test_an_unconnect_that_changes_no_settings_file_keeps_the_restart_line(
    project, env, command, capsys,
):
    client = cn.client_for(CLIENT)
    config = roaming_config(env)
    config.write_bytes(CONFIG_HOSTS["indent2"])
    pristine = config.read_bytes()
    assert run(capsys, "connect", CLIENT, str(project))[0] == report.OK
    config.write_bytes(pristine)      # the entries are already gone
    plant_lock(config)

    _, out, _ = run(capsys, "unconnect", CLIENT, str(project))
    assert client.restart in out
    assert report.client_running_before(client) not in out
    assert "is running" not in out


def test_the_running_warnings_carry_no_banned_vocabulary():
    from radialrig.tests.test_cli import FORBIDDEN_WORD

    client = cn.client_for(CLIENT)
    key = f"{client.key_prefix}alpha"
    for text in (
        report.client_running_before(client),
        report.connect_running_after(client),
        report.unconnect_running_after(client, (key, key + cn.WRITE_KEY_SUFFIX)),
        report.orphan_running_after(client),
    ):
        assert not FORBIDDEN_WORD.search(text), text
        assert client.label in text, text

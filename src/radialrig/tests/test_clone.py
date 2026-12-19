"""Tests for a project cloned onto a second computer.

Run:  uv run --no-sync --with pytest pytest src/radialrig/tests/test_clone.py -q

Two computers are two fake profiles: each has its own project list and
its own Claude Desktop settings file, and a test sits at one of them by
pointing the profile variables there. The project is set up on the first
with the real verbs, committed, and cloned with git onto the second.

A clone arrives in one of three shapes, by what its project keeps in git:
everything, the link record included; neither record; or the setup record
alone. The last group of tests pins what must not change: a folder with
files of its own where RadialRig's would go, and a project RadialRig was
removed from that kept edited files, are no clones.
"""

from __future__ import annotations

import html
import json
import re
import subprocess
import urllib.parse
from pathlib import Path

import pytest

from radialrig import cli
from radialrig import connect as cn
from radialrig import manage_web
from radialrig import mount as mnt
from radialrig import report
from radialrig import roster as ro
from radialrig import setup_web
from radialrig import skills as sk
from radialrig.tests.helpers import text_of
from radialrig.tests.test_connect import (  # noqa: F401 - helpers, by name
    CONFIG_HOSTS,
    STORE_VAR,
    command,
    fake_client,
    roaming_config,
    run,
    servers,
)
from radialrig.tests.test_manage_web import (  # noqa: F401 - helpers, by name
    CLIENT,
    connections_of,
    grid_cells,
    manage,
    pressed,
    result_of,
    roster_row,
    roster_rows,
    status_band,
    view,
)
from radialrig.tests.test_mount import _make_project, snapshot, tree
from radialrig.tests.test_setup_web import Walkthrough, card_of, walk  # noqa: F401 - walk is a fixture

LABEL = cn.CLIENTS[CLIENT].label
IGNORE = ".radialrig/.gitignore"

# What the screens say of a clone that came without its setup record.
ROW_STATUS = "No setup record"
BAND_SAID = "RadialRig's files are in this project, but its setup record is missing."
RESTORE = "Restore"
PRESS = "Restore setup record"


# --- two computers ----------------------------------------------------

class Computer:
    """One computer: its profile, and the folder its projects are in."""

    def __init__(self, base: Path, monkeypatch) -> None:
        self.env = fake_client(base)
        self.work = base / "work"
        self.work.mkdir()
        self.settings = roaming_config(self.env)
        self.settings.write_bytes(CONFIG_HOSTS["indent2"])
        self._monkeypatch = monkeypatch

    def sit(self) -> "Computer":
        """Every verb and page from here on runs on this computer."""
        for name, value in self.env.items():
            self._monkeypatch.setenv(name, value)
        return self

    def listed(self) -> list[str]:
        path = Path(self.env[STORE_VAR]) / "radialrig" / "roster.json"
        if not path.is_file():
            return []
        return [item["root"] for item in json.loads(path.read_text("utf-8"))["projects"]]


@pytest.fixture()
def first(tmp_path, monkeypatch) -> Computer:
    return Computer(tmp_path / "pc-a", monkeypatch)


@pytest.fixture()
def second(tmp_path, monkeypatch) -> Computer:
    return Computer(tmp_path / "pc-b", monkeypatch)


def git(root: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-c", "user.email=t@example.invalid", "-c", "user.name=fixture", *args],
        cwd=root, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return done.stdout


def verb(*argv) -> None:
    assert cli.main([str(a) for a in argv]) in (report.OK, report.PARTIAL)


def printed(capsys, *argv) -> str:
    """What one verb prints, and nothing printed before it."""
    capsys.readouterr()
    code, out, err = run(capsys, *(str(a) for a in argv))
    assert (code, err) == (report.OK, "")
    return out


def older_link(root: Path) -> None:
    """The project as a release before the ignore file left it: a link
    record with no note about one, and no ignore file beside it."""
    (root / IGNORE).unlink(missing_ok=True)
    path = cn.record_path(root)
    body = json.loads(path.read_text(encoding="utf-8"))
    body.pop("ignore_created", None)
    path.write_bytes(mnt._dump_manifest(body))


def set_up(first: Computer, name: str, *, keeps_out=(), connected=True) -> Path:
    """A project set up on the first computer, every skill for every
    agent, and committed but for the paths in `keeps_out`.

    Those are kept out by the clone's own exclude file, which git never
    carries along, so the clone arrives with no rule about them."""
    first.sit()
    root = _make_project(first.work / name)
    git(root, "init", "-q", ".")
    (root / ".git" / "info").mkdir(exist_ok=True)
    (root / ".git" / "info" / "exclude").write_text(
        "".join(f"{path}\n" for path in keeps_out), encoding="utf-8")
    verb("mount", root)
    verb("skill", "add", "--all", root)
    if connected:
        verb("connect", CLIENT, root)
        older_link(root)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "set up RadialRig")
    return root


def cloned(origin: Path, computer: Computer, name: str = "") -> Path:
    """The project as it arrives on another computer, resolved as every
    verb names it."""
    target = computer.work / (name or origin.name)
    git(computer.work, "clone", "-q", str(origin), str(target))
    computer.sit()
    return target.resolve()


def whole(first: Computer, second: Computer, name: str = "lap-times") -> Path:
    """A clone of a project that commits everything, its link record
    included."""
    root = cloned(set_up(first, name), second)
    assert cn.record_path(root).is_file() and mnt.is_mounted(root)
    return root


def bare(first: Computer, second: Computer, name: str = "lap-times", *, edit=()) -> Path:
    """A clone of a project that keeps RadialRig's own folder and Claude
    Code's skills out of git. `edit` names files the project changed."""
    origin = set_up(first, name, keeps_out=(".radialrig/", ".claude/"))
    for rel in edit:
        (origin / rel).write_text("# Changed here\n", encoding="utf-8")
    if edit:
        git(origin, "commit", "-qam", "our own words")
    root = cloned(origin, second)
    assert not (root / ".radialrig").exists() and not (root / ".claude").exists()
    return root


def add_a_project(run_, root: Path) -> str:
    """Add a project, opened on a folder the way its field opens it."""
    return view(run_, manage_web.SETUP, root=root)


def restore(run_, page: str) -> str:
    """The screen's one press, posted to the target it was drawn with."""
    target = html.unescape(re.search(r'<form method="post" action="([^"]+)">', page).group(1))
    buttons = re.findall(r'<button class="primary" type="submit" name="action" '
                         r'value="([^"]+)">([^<]*)</button>', page)
    assert [words for _, words in buttons] == [PRESS]
    status, done, _ = run_.request(
        "POST", target,
        body=urllib.parse.urlencode({"token": run_.session.token, "action": buttons[0][0]}),
        headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert status == 200, done
    return done


# --- a clone committed whole ------------------------------------------

def test_a_whole_clone_opens_on_its_own_screen_and_joins_the_list(
    first, second, command, manage,
):
    root = whole(first, second)
    before = tree(root)
    assert second.listed() == []

    page = add_a_project(manage(), root)
    assert 'class="screen project"' in page
    assert second.listed() == [str(root)]
    assert tree(root) == before, "opening a set-up folder wrote into it"


def test_setup_on_a_whole_clone_adds_it_to_the_list(first, second, command, walk):
    root = whole(first, second)
    before = tree(root)
    assert "already set up" in walk(root).page()
    assert second.listed() == [str(root)]
    assert tree(root) == before


def test_another_computers_link_reads_as_not_connected_and_connect_replaces_it(
    first, second, command, capsys, manage,
):
    root = whole(first, second)
    theirs = first.settings.read_bytes()
    ro.record_seen(root)

    assert f"; not registered with {LABEL};" in printed(capsys, "projects")
    run_ = manage()
    assert [row[2:] for row in roster_rows(run_.page())] == [
        ("Working", f"{LABEL} not connected, {len(sk.catalog_names())} skills", "")]
    page = view(run_, manage_web.PROJECT, root=root)
    assert [said for _, said, _ in status_band(page)] == [
        "RadialRig is working in this project."]
    assert "Not connected" in text_of(connections_of(page))

    done = pressed(run_, {"action": manage_web.CONNECT, "root": str(root),
                          "client": CLIENT}, confirm=True)
    assert result_of(done)[0] == manage_web.RESULT_DONE, result_of(done)
    assert result_of(done)[1].startswith(f"Connected {LABEL}.")
    assert cn.is_connected(root, CLIENT)
    body = json.loads(cn.record_path(root).read_text(encoding="utf-8"))
    assert [item["path"] for item in body["copies"]] == [second.settings.as_posix()]
    for key, entry in body["entries"].items():
        assert servers(second.settings)[key] == entry
    assert first.settings.read_bytes() == theirs, "the other computer's settings changed"


@pytest.mark.parametrize("press", ["verb", "Disconnect", "Remove"])
def test_another_computers_link_record_is_removed_as_a_file(
    first, second, command, capsys, manage, press,
):
    """The verb, a Disconnect press from a screen drawn earlier, and
    Remove from this project each delete the record, and write to neither
    computer's settings."""
    root = whole(first, second)
    theirs, ours = first.settings.read_bytes(), second.settings.read_bytes()
    if press == "verb":
        out = printed(capsys, "unconnect", CLIENT, root)
        assert "Nothing was left behind" not in out, "said of settings it never read"
    elif press == "Disconnect":
        done = pressed(manage(), {"action": manage_web.UNCONNECT, "root": str(root),
                                  "client": CLIENT}, confirm=True)
        assert result_of(done)[0] == manage_web.RESULT_DONE, result_of(done)
    else:
        done = pressed(manage(), {"action": manage_web.REVERSAL, "root": str(root)},
                       confirm=True)
        assert result_of(done)[0] == manage_web.RESULT_DONE, result_of(done)
        assert not mnt.is_mounted(root)
    assert not cn.record_path(root).exists()
    assert first.settings.read_bytes() == theirs
    assert second.settings.read_bytes() == ours


def test_a_leftover_link_record_alone_can_still_be_removed(
    first, second, command, manage,
):
    """Nothing else of RadialRig's is in the folder: the card and the line
    speak of the record, and of no connection, since none was here."""
    root = whole(first, second)
    verb("unmount", root)
    verb("skill", "remove", sk.catalog_names()[0], root)
    for name in sk.catalog_names()[1:]:
        verb("skill", "remove", name, root)
    assert cn.record_path(root).is_file()
    ours = second.settings.read_bytes()
    run_ = manage()
    fields = {"action": manage_web.REVERSAL, "root": str(root)}
    card = text_of(pressed(run_, fields))
    assert "Removes a connection record another computer left in this project." in card
    assert f"{LABEL} connection" not in card
    tone, sentence, warning, _ = result_of(pressed(run_, fields, confirm=True))
    assert (tone, warning) == (manage_web.RESULT_DONE, "")
    assert sentence == (
        "Removed a connection record another computer left in this project. "
        f"{LABEL}'s settings weren't changed.")
    assert not cn.record_path(root).exists()
    assert second.settings.read_bytes() == ours


# --- a clone without its record ---------------------------------------

def test_a_clone_without_its_record_is_put_right_with_one_press(
    first, second, command, manage,
):
    root = bare(first, second)
    before = tree(root)
    run_ = manage()

    page = add_a_project(run_, root)
    said = text_of(page)
    assert PRESS in said, said
    assert "treat" not in said, "nothing here is kept"
    assert tree(root) == before, "drawing the screen wrote something"
    assert second.listed() == []

    done = restore(run_, page)
    assert 'class="screen project"' in done
    assert result_of(done)[0] == manage_web.RESULT_DONE
    assert mnt.is_mounted(root)
    assert git(root, "status", "--porcelain", "-uall") == "?? .radialrig/mount.json\n"
    assert second.listed() == [str(root)]

    # What this computer still lacks shows on the screen it lands on, and
    # each can be put right from there.
    agents = [harness.label for harness in sk.HARNESSES.values()]
    cells = grid_cells(done)
    for name in sk.catalog_names():
        assert cells[(name, agents[0])][0] == "off"
        assert cells[(name, agents[1])][0] == "on"
    assert "Not connected" in text_of(connections_of(done))
    added = pressed(run_, {"action": manage_web.SKILL_ADD_ALL, "root": str(root),
                           "harness": next(iter(sk.HARNESSES))}, confirm=True)
    assert {kind for (_, agent), (kind, _) in grid_cells(added).items()
            if agent == agents[0]} == {"on"}
    linked = pressed(run_, {"action": manage_web.CONNECT, "root": str(root),
                            "client": CLIENT}, confirm=True)
    assert result_of(linked)[0] == manage_web.RESULT_DONE
    assert cn.is_connected(root, CLIENT)


def test_a_clone_without_its_record_says_so_wherever_it_is_listed(
    first, second, command, capsys, manage,
):
    root = bare(first, second)
    ro.record_seen(root)
    run_ = manage()

    page = run_.page()
    assert [(row[2], row[4]) for row in roster_rows(page)] == [(ROW_STATUS, RESTORE)]
    # The row and its button both open Add a project on that folder.
    row = roster_row(page, root.name)
    assert re.findall(r'name="view" value="([^"]+)"', row) == [manage_web.SETUP] * 2
    assert [said for _, said, _ in status_band(view(run_, manage_web.PROJECT, root=root))] == [
        BAND_SAID]

    out = printed(capsys, "projects")
    assert "radialrig adopt" in out and "not mounted" not in out


def test_the_restore_screen_lists_what_it_would_keep_before_the_press(
    first, second, command, manage,
):
    edited = ("docs/templates/plan.md", "docs/templates/spec.md")
    root = bare(first, second, edit=edited)
    run_ = manage()
    page = add_a_project(run_, root)
    listed = [html.unescape(text) for text in re.findall(
        r"<code>([^<]*)</code>", page.split('<ul class="attention">', 1)[1].split("</ul>", 1)[0])]
    assert listed == sorted(edited)

    kept = {rel: (root / rel).read_bytes() for rel in edited}
    restore(run_, page)
    assert mnt.is_mounted(root)
    verb("unmount", root)
    assert {rel: (root / rel).read_bytes() for rel in edited} == kept


def test_setup_restores_a_clones_record_on_its_own_screen(first, second, command, walk):
    root = bare(first, second)
    run_: Walkthrough = walk(root)
    assert PRESS in text_of(run_.page())
    value = re.search(r'<button class="primary" type="submit" name="action" '
                      r'value="([^"]+)">', run_.page()).group(1)
    status, done, _ = run_.post({"token": run_.session.token, "action": value})
    assert status == 200
    assert 'class="screen setup done"' in done
    assert run_.wait() == report.OK
    assert mnt.is_mounted(root)
    assert second.listed() == [str(root)]


def test_a_restore_that_cannot_write_says_so_and_leaves_the_folder(
    first, second, command, manage, monkeypatch,
):
    root = bare(first, second)
    run_ = manage()
    page = add_a_project(run_, root)
    before = tree(root)
    original = Path.write_bytes

    def refused(self, data):
        if self.name == "mount.json":
            raise OSError("no room")
        return original(self, data)

    monkeypatch.setattr(Path, "write_bytes", refused)
    done = restore(run_, page)
    head, said, details = card_of(done)
    assert head == "Restore the setup record for lap-times"
    assert "nothing was changed" in said and "no room" in details
    assert tree(root) == before and second.listed() == []


def test_a_press_on_a_folder_put_right_meanwhile_opens_its_screen(
    first, second, command, manage,
):
    root = bare(first, second)
    run_ = manage()
    page = add_a_project(run_, root)
    verb("adopt", root)
    record = (root / mnt.MANIFEST_REL).read_bytes()
    done = restore(run_, page)
    assert 'class="screen project"' in done and result_of(done) is None
    assert (root / mnt.MANIFEST_REL).read_bytes() == record


def test_a_record_lost_on_this_computer_is_brought_back_the_same_way(
    first, command, manage,
):
    root = set_up(first, "lap-times", connected=False).resolve()
    (root / mnt.MANIFEST_REL).unlink()
    run_ = manage()
    assert [(row[2], row[4]) for row in roster_rows(run_.page())] == [(ROW_STATUS, RESTORE)]
    restore(run_, add_a_project(run_, root))
    assert mnt.is_mounted(root)


# --- a clone with its setup record alone ------------------------------

def test_a_clone_with_its_setup_record_opens_its_screen_and_joins_the_list(
    first, second, command, manage,
):
    root = cloned(set_up(first, "lap-times", keeps_out=(cn.CONNECT_REL,)), second)
    assert mnt.is_mounted(root) and not cn.record_path(root).exists()
    before = tree(root)
    page = add_a_project(manage(), root)
    assert 'class="screen project"' in page
    assert second.listed() == [str(root)]
    assert tree(root) == before


# --- what is no clone -------------------------------------------------

def own_template(root: Path) -> None:
    (root / "docs" / "templates").mkdir(parents=True)
    (root / "docs" / "templates" / "plan.md").write_text("# Ours\n", encoding="utf-8")


def own_gitkeeps(root: Path) -> None:
    """The folders many projects keep, held in git the usual way, and a
    CLAUDE.md that already points at AGENTS.md as RadialRig's would."""
    (root / "AGENTS.md").write_text("# House rules\n", encoding="utf-8")
    (root / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
    for rel in ("docs/decisions/.gitkeep", "docs/plans/.gitkeep"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(b"")


@pytest.mark.parametrize("own, blockers", [
    (own_template, "1 file in this folder is in the way."),
    (own_gitkeeps, "2 files in this folder are in the way."),
])
def test_a_folder_never_set_up_is_not_a_clone(
    first, command, capsys, manage, own, blockers,
):
    first.sit()
    root = _make_project(first.work / "lap-notes").resolve()
    own(root)
    ro.record_seen(root)
    run_ = manage()
    assert [(row[2], row[4]) for row in roster_rows(run_.page())] == [("Not set up", "Set up")]
    head, said, _ = card_of(add_a_project(run_, root))
    assert head == "Set up RadialRig in lap-notes"
    assert said.startswith(blockers)
    out = printed(capsys, "projects")
    assert "not mounted" in out and "radialrig adopt" not in out


def test_a_removed_project_that_kept_edited_files_is_not_a_clone(
    first, command, capsys, manage,
):
    root = set_up(first, "lap-times").resolve()
    for rel in ("docs/templates/plan.md", "docs/spec.md"):
        with (root / rel).open("a", encoding="utf-8") as out:
            out.write("\nOur own words.\n")
    run_ = manage()
    pressed(run_, {"action": manage_web.REVERSAL, "root": str(root)}, confirm=True)
    assert not mnt.is_mounted(root)
    assert set(snapshot(root)) >= {"docs/templates/plan.md", "docs/spec.md"}

    assert [(row[2], row[4]) for row in roster_rows(run_.page())] == [("Not set up", "Set up")]
    head, said, _ = card_of(add_a_project(run_, root))
    assert head == "Set up RadialRig in lap-times"
    assert said.startswith("2 files in this folder are in the way.")
    out = printed(capsys, "projects")
    assert "not mounted" in out and "radialrig adopt" not in out


def test_a_folder_inside_a_set_up_project_is_still_refused(first, command, manage):
    parent = set_up(first, "team-radio", connected=False).resolve()
    inner = parent / "briefings"
    inner.mkdir()
    page = add_a_project(manage(), inner)
    assert card_of(page)[1].startswith("This folder is already part of team-radio.")
    assert setup_web.OPEN_PROJECT.format(parent="team-radio") in text_of(page)


# --- an agent on a computer without RadialRig -------------------------

def test_the_seeded_route_map_says_what_to_do_when_the_tools_dont_start(first):
    first.sit()
    root = _make_project(first.work / "lap-times")
    verb("mount", root)
    said = " ".join((root / "AGENTS.md").read_text(encoding="utf-8").split())
    tools = said.split("### Tools", 1)[1].split("###", 1)[0]
    assert ("When the RadialRig tools fail to start, RadialRig may not be installed "
            "on this computer: say so to the person, and work from the files under "
            "Paths.") in tools

"""Helpers the public test files share.

pytest collects nothing here: the name does not start with `test_`.
Each test file imports what it uses by name, as the files already do
from test_connect.py and test_mount.py. This module imports no test
module, so any of them can import it. The helpers that need
test_connect's fake client profile keep their one copy in a test file
instead: `env` in test_connect.py, and `client_here`, `roster_file` and
`registered` in test_manage_web.py.
"""

from __future__ import annotations

import html
import http.client
import re
import threading
from pathlib import Path

import pytest

from radialrig import setup_web
from radialrig.activity_log import log_path
from radialrig.paths import packaged_skills
from radialrig.roster import roster_path

# `CODEX_HOME` keeps `radialrig projects` off this developer's own Codex
# settings: on Windows `Path.home()` stays real.
PROFILE_VARS = ("APPDATA", "LOCALAPPDATA", "HOME", "XDG_DATA_HOME", "CODEX_HOME")

# This developer's own project list and log. Read as this module loads,
# before any test moves the profile variables, so both name the real
# files on every platform the engine keeps them on.
REAL_ROSTER = roster_path()
REAL_LOG = log_path()


def mentions(path: Path | None, base: Path) -> int:
    """How often the file names `base`, a test's own folder.

    The two tests that guard the real files compare this before and after,
    never the whole file: a RadialRig server of another session may write
    to the real log while the suite runs. The folder's name is counted,
    not its path, because the project list escapes a Windows path.
    """
    if path is None or not path.is_file():
        return 0
    return path.read_text(encoding="utf-8", errors="replace").count(base.name)


def isolate(monkeypatch, base: Path, git_template: Path) -> None:
    """Point the per-user profile variables at folders under `base`, and
    git's template folder at an empty one.

    conftest.py does this for every test. A fixture that builds a
    repository once for a whole module runs before that, so it calls this
    itself, and git sees the same settings either way: no global config,
    and no sample hooks copied into the repository.
    """
    for name in PROFILE_VARS:
        monkeypatch.setenv(name, str(base / "profile" / name.lower()))
    monkeypatch.setenv("GIT_TEMPLATE_DIR", str(git_template))


def unset(monkeypatch, *names: str) -> None:
    """Take each variable out of the environment, set or not.

    Absent, not empty: conftest.py points the profile variables at
    folders under tmp_path, and a caller here wants them gone instead.
    """
    for name in names:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def no_real_client(monkeypatch):
    """Belt and braces: no test in a file that imports this may reach this
    machine's own client.

    The page's connect offer and the connect verbs read these two
    variables. Without this, a developer with the client installed would
    run a different suite from one without it, and a test that forgets to
    inject a fake profile could edit a real settings file. A test that
    wants a client injects its own directories. Each importing file keeps
    a test of its own that shows the fixture applies there.
    """
    unset(monkeypatch, "APPDATA", "LOCALAPPDATA")


# --- the two page servers ---------------------------------------------

TIMEOUT = 20


class PageRun:
    """One page server run, driven over HTTP from this process.

    A subclass says which page it serves in `_serve`; this class owns the
    worker thread, the ready signal, the lifecycle and plain requests.
    """

    def __init__(self) -> None:
        self.session = None
        self.code: int | None = None
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _serve(self, on_ready) -> int:
        raise NotImplementedError

    def _run(self) -> None:
        self.code = self._serve(self._on_ready)

    def _on_ready(self, session) -> None:
        self.session = session
        self._ready.set()

    def start(self):
        self._thread.start()
        assert self._ready.wait(TIMEOUT), "the server never reported ready"
        return self

    # --- lifecycle ---

    @property
    def running(self) -> bool:
        return self._thread.is_alive()

    def wait(self) -> int:
        """The server is expected to stop itself. Returns the exit code."""
        self._thread.join(TIMEOUT)
        assert not self._thread.is_alive(), "the server is still running"
        return self.code

    def stop(self) -> int:
        if self._thread.is_alive():
            self.session.finish(self.session.outcome)
        self._thread.join(TIMEOUT)
        return self.code

    # --- requests ---

    def _connect(self) -> http.client.HTTPConnection:
        return http.client.HTTPConnection(
            setup_web.HOST, self.session.port, timeout=TIMEOUT,
        )

    def request(self, method: str, path: str, *, body=None, headers=None):
        conn = self._connect()
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            payload = response.read().decode("utf-8")
            return response.status, payload, dict(response.getheaders())
        finally:
            conn.close()

    def get(self, path: str, **kwargs):
        return self.request("GET", path, **kwargs)


# --- reading a page ---------------------------------------------------

TAGS = re.compile(r"<[^>]+>")
# A folder path drawn in pieces that wrap only after a separator
# (`setup_web.folder_path`) reads as one path.
PIECES = re.compile(r'<span class="seg">([^<]*)</span>(?:<wbr>)?')
COMMANDS_BLOCK = '<div class="commands"><h3>Commands</h3>'
COPY_ITEM = re.compile(
    r'(<div data-for="[^"]*"( hidden)?>)?<div class="copy-line"><code>[^<]*</code>'
    r'<button class="copy" type="button" data-copy="([^"]*)"')


def main_of(page: str) -> str:
    """The page's own body, markup and all."""
    return page.split("<main>", 1)[-1].split("</main>", 1)[0]


def visible(page: str) -> str:
    body = page.split("<main>", 1)[-1].split("</main>", 1)[0]
    return TAGS.sub(" ", PIECES.sub(r"\1", body))


def text_of(page: str) -> str:
    """What the page reads as: tags gone, runs of whitespace collapsed.

    A line of the command line's own report can be split across elements
    — the already-mounted heading sets the project path in its own
    `<code>` — so parity is checked against the rendered text rather than
    against raw markup.
    """
    return " ".join(html.unescape(visible(page)).split())


def shown_commands(page: str) -> list[str]:
    """The commands Details lists before the press, as the last post left
    the boxes: a line whose box is unticked is drawn hidden."""
    body = main_of(page)
    if COMMANDS_BLOCK not in body:
        return []
    block = body.split(COMMANDS_BLOCK, 1)[1].split("</details>", 1)[0]
    return [html.unescape(line) for _, hidden, line in COPY_ITEM.findall(block)
            if not hidden]


def strings_in(value) -> list[str]:
    """Every string a constant carries, table or not."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in strings_in(item)]
    if isinstance(value, (list, tuple, set)):
        return [text for item in value for text in strings_in(item)]
    return []


# --- files and skills -------------------------------------------------

def flowed(text: str) -> str:
    """The text with line wrapping removed, for phrase assertions.

    The shipped file is wrapped for reading; a rule that happens to
    straddle a line break is the same rule, and a test that failed on
    the rewrap would be pinning the margin rather than the behaviour.
    """
    return " ".join(text.split())


def unmet(text: str, says=(), never_says=()) -> list[str]:
    """Each phrase of a skill's table the text breaks: one in `says` it
    lacks, or one in `never_says` it carries. Empty when it keeps them all,
    so a failure lists every broken phrase at once."""
    return ([f"missing: {phrase}" for phrase in says if phrase not in text]
            + [f"present: {phrase}" for phrase in never_says if phrase in text])

def record(
    rid: str = "D-90",
    status: str = "in-force",
    scope: str = "test scope",
    first_line: str | None = None,
    body_extra: str = "",
    omit: str | None = None,
    last_verified: str = "2026-08-01",
    replaced_by: str = "none",
) -> str:
    """A governed decision record's text, for the checker's seeded cases."""
    fields = {
        "id": rid, "title": "Test record", "type": "decision",
        "status": status, "grade": "decided", "owner": "tester",
        "scope": scope, "effective": "2026-08-01",
        "last-verified": last_verified,
        "supersedes": "none", "replaced-by": replaced_by,
        "depends-on": "none",
    }
    if omit:
        fields.pop(omit)
    fm = "\n".join(f"{k}: {v}" for k, v in fields.items())
    first = first_line if first_line is not None else f"**Status: {status}.**"
    return f"---\n{fm}\n---\n\n{first}\n\n## Ruling\n\nTest.\n{body_extra}"


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def blobs(root: Path) -> dict[str, bytes]:
    """Every byte under docs/, so a refusal can be shown to have moved none."""
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted((root / "docs").rglob("*")) if p.is_file()
    }


@pytest.fixture(scope="module")
def skills_dir() -> Path:
    root = packaged_skills()
    assert root is not None, "this installation ships no skill sources"
    return root

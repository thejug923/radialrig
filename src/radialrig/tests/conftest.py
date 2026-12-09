"""Suite-wide setup: the profile isolation, and the starting project.

PLAN-0008 Phase 3, widened by PLAN-0009 Phase 2. The roster lives at a
path built from the `STORES` row serving this platform, and the connect
kit finds a client's settings from `APPDATA`, `LOCALAPPDATA` and `HOME`.
Once the four verbs keep the roster as a side entry, any test that
drives a verb through `cli.main` would write this developer's own
roster. So the isolation is set here, once, for every test in the suite
rather than module by module.

Every variable points at a fresh directory under the test's own
`tmp_path`, which does not exist until something creates it: discovery
finds no client there, and a roster write lands inside tmp_path. The
set spans both platforms' tables on every platform — a variable no
table row reads here is harmless, and one a row does read is the leak.
A test that wants one gone, or pointed at a fake profile of its own,
sets it in its own fixture and wins — monkeypatch layers, and undoes in
reverse.

`HOME` on Linux also moves `Path.home()`, which is what keeps the
manage page's uv paths and the connect kit's config-directory lookup
inside tmp_path. On Windows `Path.home()` reads `USERPROFILE`, which
stays real: nothing in the product builds a written path from it.

`GIT_TEMPLATE_DIR` names an empty folder for every test, so `git init`
copies no sample hooks into each throwaway repository. Git reads the
setting only when it creates a repository, and the engine never does,
so only the tests' own git calls see it.

`project` is the starting project most test files mount into, kept here
so each file takes it by name rather than writing it out.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from radialrig.tests.helpers import PROFILE_VARS, isolate  # noqa: F401 - PROFILE_VARS, by name
from radialrig.tests.test_mount import _make_project


@pytest.fixture(scope="session")
def empty_git_template(tmp_path_factory) -> Path:
    """An empty folder for git to copy its templates from."""
    return tmp_path_factory.mktemp("git-template")


@pytest.fixture(autouse=True)
def isolated_profile(tmp_path, monkeypatch, empty_git_template):
    """Point the per-user profile variables inside this test's tmp_path."""
    isolate(monkeypatch, tmp_path, empty_git_template)


@pytest.fixture()
def project(tmp_path) -> Path:
    """A fixture project with no git history: the tests that take it do
    not need one, and `git init` in every case would dominate the run.
    test_mount's `host` is the git-backed one."""
    return _make_project(tmp_path / "sample-project")

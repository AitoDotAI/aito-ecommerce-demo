"""A plain local `pytest` is green and CI runs every offline test (td-20261222120123217008).

Before this, a plain run on a fresh checkout gave 101 failures and errors (missing generated fixtures, and live checks with
no Aito), so a real regression hid in the noise. CI meanwhile `--ignore`d tests/test_live_smoke.py, whose tests are offline."""

from __future__ import annotations

import re
from pathlib import Path

from tests import conftest

ROOT = Path(__file__).resolve().parents[1]


def test_ci_ignores_no_test_file_the_conftest_does_not_already_keep_out():
    # The live checks are kept out of a directory run by the conftest (opt in with AITO_LIVE_TESTS=1), so CI needs no
    # --ignore of its own; an --ignore in the workflow is how an offline file got dropped from CI unnoticed.
    workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    assert re.findall(r"--ignore=\S+", workflow) == []


def test_the_live_files_are_the_ones_that_need_a_reachable_aito():
    for name in conftest.LIVE_FILES:
        source = (ROOT / "tests" / name).read_text(encoding="utf-8")
        assert "check_connectivity()" in source, f"{name} is kept out as live but never checks for an Aito"
    offline = [p.name for p in (ROOT / "tests").glob("test_*.py") if p.name not in conftest.LIVE_FILES and p.name != Path(__file__).name]
    for name in offline:
        assert "check_connectivity()" not in (ROOT / "tests" / name).read_text(encoding="utf-8"), f"{name} needs a live Aito: add it to LIVE_FILES"


def test_the_generated_fixtures_are_the_gitignored_ones():
    ignored = {line.strip() for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()}
    assert {f"data/{name}" for name in conftest.GENERATED_FIXTURES} <= ignored

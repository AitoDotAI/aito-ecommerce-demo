"""Shared fixtures."""

from __future__ import annotations

import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# The live checks need a reachable Aito (they read the project's dotenv file, so on a configured checkout they would query the
# real database). A directory run leaves them out; `./do aito-check` names its file and still runs it, and AITO_LIVE_TESTS=1
# brings them back into a directory run. tests/test_plain_run.py keeps this list honest (td-20261222120123217008).
LIVE_FILES = ("test_aito_check.py", "test_claims_live.py")
collect_ignore = [] if os.environ.get("AITO_LIVE_TESTS") == "1" else list(LIVE_FILES)

# Generated, not committed (ADR 0021, ADR 0040; byte-stable: tests/test_generation_is_byte_stable.py). A run that finds one
# missing generates the whole deterministic set first (about 35 s), as CI does, instead of erroring in ~100 tests.
GENERATED_FIXTURES = ("impressions.json", "contexts.json", "experiment_showings.json")


def pytest_sessionstart(session):
    missing = [name for name in GENERATED_FIXTURES if not (ROOT / "data" / name).exists()]
    if not missing:
        return
    print(f"\nGenerated fixtures missing ({', '.join(missing)}): running `python -m data.generate_fixtures` first (about 35 s)", file=sys.stderr)
    done = subprocess.run([sys.executable, "-m", "data.generate_fixtures"], cwd=ROOT, capture_output=True, text=True)
    if done.returncode != 0:
        pytest.exit(f"Generating the fixtures failed (exit {done.returncode}); run `./do generate-fixtures` to see why:\n{done.stderr[-2000:]}", returncode=1)
    still = [name for name in GENERATED_FIXTURES if not (ROOT / "data" / name).exists()]
    if still:
        pytest.exit(f"data.generate_fixtures finished but did not write {', '.join(still)}", returncode=1)


@pytest.fixture
def app_module(monkeypatch):
    """`src.app`, imported offline: no polling thread or warmup (AITO_SKIP_STARTUP_WARMUP), a placeholder Aito.

    Importing the app loads the repository's dotenv file into `os.environ`; that is undone afterwards, or a later
    test would see another test's configuration (the Ask model name, for one)."""
    saved = dict(os.environ)
    monkeypatch.setenv("AITO_SKIP_STARTUP_WARMUP", "1")
    monkeypatch.setenv("AITO_API_URL", "https://example.invalid")
    monkeypatch.setenv("AITO_API_KEY", "not-a-real-key")
    sys.modules.pop("src.app", None)
    module = importlib.import_module("src.app")
    yield module
    sys.modules.pop("src.app", None)
    os.environ.clear()
    os.environ.update(saved)

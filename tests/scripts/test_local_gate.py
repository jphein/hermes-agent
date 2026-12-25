"""``scripts/local-gate.sh`` is this fork's stand-in for ``.github/workflows/tests.yml``
(GitHub Actions are off on the fork). These tests pin the two together, so the local gate
cannot drift from what the workflow would have run: the Python version and extras of the
``uv sync``, the uv and ripgrep pins, the blanked API keys, and the e2e job's pytest call.
The dry run also shows the stage order without running anything.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
GATE = REPO_ROOT / "scripts" / "local-gate.sh"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "tests.yml"


def _workflow() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def _gate() -> str:
    return GATE.read_text(encoding="utf-8")


def _sync_commands(text: str) -> list[tuple[str, str]]:
    return re.findall(r"uv sync --locked --python (\S+)((?: --extra \S+)+)", text)


def _gate_value(name: str) -> str:
    """A top-level ``NAME=value``, ``NAME="value"`` or ``NAME=(a b c)`` assignment in the gate."""
    m = re.search(r'^%s=(?:"([^"]*)"|\(([^)]*)\)|(\S+))' % re.escape(name), _gate(), re.M)
    assert m, "scripts/local-gate.sh has no top-level %s= line" % name
    return next(g for g in m.groups() if g is not None)


def test_workflow_jobs_sync_the_same_set():
    commands = _sync_commands(_workflow())
    assert len(commands) >= 2, commands  # the test job and the e2e job
    assert len(set(commands)) == 1, commands


def test_python_version_and_extras_match_the_workflow():
    python, extras = _sync_commands(_workflow())[0]
    assert _gate_value("PYTHON_VERSION") == python
    assert _gate_value("EXTRAS").split() == extras.split()[1::2]


def test_uv_pin_matches_the_workflow():
    pins = set(re.findall(r'^\s+version: "([0-9.]+)"', _workflow(), re.M))
    assert len(pins) == 1, pins
    assert _gate_value("UV_VERSION") == pins.pop()


def test_ripgrep_pin_matches_the_workflow():
    wf = _workflow()
    assert {_gate_value("RG_VERSION")} == set(re.findall(r"RG_VERSION=(\S+)", wf))
    assert {_gate_value("RG_SHA256")} == set(re.findall(r"RG_SHA256=(\S+)", wf))


def test_blanked_api_keys_match_the_workflow():
    keys = set(re.findall(r'^\s+([A-Z][A-Z0-9_]*_API_KEY): ""\s*$', _workflow(), re.M))
    assert keys, "tests.yml blanks no API key"
    assert set(_gate_value("BLANK_KEYS").split()) == keys


def test_the_e2e_job_is_run_as_the_workflow_runs_it():
    assert "python -m pytest tests/e2e/ -v --tb=short" in _workflow()
    assert re.search(r"-m pytest tests/e2e/ -v --tb=short", _gate())


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_dry_run_lists_the_stages_in_order_and_runs_nothing(tmp_path):
    # A PATH with no uv or rg on purpose: a dry run reports a missing tool, it never exits 69.
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "HERMES_TEST_WORKERS": "3"}
    p = subprocess.run(
        ["bash", str(GATE), "--dry-run"],
        cwd=REPO_ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    assert re.findall(r"^gate: (\S+) start$", p.stdout, re.M) == ["python", "sync", "tests", "e2e"]
    assert re.search(r"^gate: workers 3$", p.stdout, re.M), p.stdout
    assert "gate: DRY-RUN done (nothing ran)" in p.stdout
    assert not re.search(r"^gate: \S+ (ok|FAILED)", p.stdout, re.M), p.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_dry_run_caps_workers_on_a_shared_host(tmp_path):
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)}
    p = subprocess.run(
        ["bash", str(GATE), "--dry-run"],
        cwd=REPO_ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60,
    )
    m = re.search(r"^gate: workers (\d+)$", p.stdout, re.M)
    assert m, p.stdout
    assert 1 <= int(m.group(1)) <= 8

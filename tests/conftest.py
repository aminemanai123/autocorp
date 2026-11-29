import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AUTOCORP_LLM", "fake")


@pytest.fixture(scope="session", autouse=True)
def generated_scenarios():
    """data/team_scenarios/*.yaml is generated and git-ignored: a fresh checkout has none, which silently skipped
    tests/trust/test_niche.py::test_team_scenarios_on_disk_pass. Generate them (deterministic, seed 7) when missing."""
    root = Path(__file__).resolve().parents[1]
    if not list((root / "data" / "team_scenarios").glob("*.yaml")):
        subprocess.run([sys.executable, "-m", "eval.generate_scenarios"], cwd=root, check=True, capture_output=True)

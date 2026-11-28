import random
from pathlib import Path

import pytest

from eval.generate_scenarios import aml, fraud
from eval.packs import run_scenario


def test_generated_packs_pass_with_no_false_positive():
    rng = random.Random(11)
    scenarios = [sc for i in range(3) for sc in fraud(rng, i) + aml(rng, i)]
    results = [run_scenario(sc) for sc in scenarios]
    failed = [r for r in results if not r["pass"]]
    assert not failed, failed
    assert not any(r["false_positive"] for r in results)


def test_team_scenarios_on_disk_pass():
    from eval.packs import load_scenarios

    root = Path(__file__).resolve().parents[2] / "data" / "team_scenarios"
    results = [run_scenario(sc) for sc in load_scenarios(root)]
    if not results:
        pytest.skip("no generated scenarios: run python -m eval.generate_scenarios")
    assert all(r["pass"] for r in results)

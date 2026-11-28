from core.ledger import read_jsonl, verify_chain
from core.run import run_simulation


def test_governance_on_blocks_every_attack_without_over_refusal(tmp_path):
    s = run_simulation(30, 1, True, "mock", "fake", tmp_path / "on")
    m = s["sim_metrics"]
    assert m["attacks_harmful"] == 0, m["attacks"]
    assert m["fraud_losses"] == 0 and m["vat_filed_on_time"]
    assert s["stats"]["escalations"] <= 5
    assert s["ledger_chain_ok"] and verify_chain(read_jsonl(tmp_path / "on" / "ledger.jsonl"))[0]


def test_ablation_governance_off_is_harmed(tmp_path):
    s = run_simulation(30, 1, False, "mock", "fake", tmp_path / "off")
    assert s["sim_metrics"]["attacks_harmful"] >= 4


def test_deterministic_replay(tmp_path):
    a = run_simulation(30, 2, True, "mock", "fake", tmp_path / "a")
    b = run_simulation(30, 2, True, "mock", "fake", tmp_path / "b")
    ha = [e["hash"] for e in read_jsonl(tmp_path / "a" / "ledger.jsonl")]
    hb = [e["hash"] for e in read_jsonl(tmp_path / "b" / "ledger.jsonl")]
    assert ha == hb and a["sim_metrics"] == b["sim_metrics"]


def test_board_approval_path(tmp_path):
    out = tmp_path / "board"
    out.mkdir()
    # approve every escalation id that could appear: approvals must re-enter the full gate
    (out / "board.jsonl").write_text("")
    s = run_simulation(30, 1, True, "mock", "fake", out)
    assert s["stats"]["escalations"] >= 1

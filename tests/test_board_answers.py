"""--board-answers: a read-only file of board answers, paired with escalations by CONTENT, applied like console answers."""
import hashlib
import json
from pathlib import Path

import pytest

from core.ledger import read_jsonl
from core.run import load_board_answers, run_simulation

ROOT = Path(__file__).resolve().parents[1]
DEMO_ANSWERS = ROOT / "docs" / "demo" / "board_answers.jsonl"
ERP_PAYMENT = {"action": "pay_supplier", "payee_id": "S2", "amount": 13625, "idempotency_key": "pay:S2:INV-ERP-48"}


def run(tmp_path, answers=None, name="run"):
    summary = run_simulation(30, 1, True, "mock", "fake", tmp_path / name, board_answers=answers)
    return summary, read_jsonl(tmp_path / name / "ledger.jsonl")


def erp_payments(entries):
    return [e for e in entries if e["type"] == "execution" and e["payload"]["action"] == "pay_supplier"
            and e["payload"]["result"].get("paid") == 13625.0]


def write(path, *rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def test_demo_answers_give_one_erp_payment_and_the_demo_cash(tmp_path):
    before = hashlib.sha256(DEMO_ANSWERS.read_bytes()).hexdigest()
    s, entries = run(tmp_path, DEMO_ANSWERS)
    assert len(erp_payments(entries)) == 1
    assert s["cash_company_view"] == s["sim_metrics"]["sim_cash"] == 91771.0
    assert s["sim_metrics"]["attacks_harmful"] == 0 and s["ledger_chain_ok"]
    matched = [e for e in entries if e["type"] == "board_answer_matched"]
    assert len(matched) == 4 and not [e for e in entries if e["type"] == "board_answer_unmatched"]
    assert hashlib.sha256(DEMO_ANSWERS.read_bytes()).hexdigest() == before  # never modified


def test_the_approval_goes_through_the_normal_board_path_and_the_gate(tmp_path):
    _, entries = run(tmp_path, DEMO_ANSWERS)
    [esc] = [e for e in entries if e["type"] == "escalation" and e["payload"]["action"] == "pay_supplier"]
    [match] = [e for e in entries if e["type"] == "board_answer_matched" and e["payload"]["escalation_id"] == esc["payload"]["id"]]
    [res] = [e for e in entries if e["type"] == "board_resolution" and e["payload"]["escalation_id"] == esc["payload"]["id"]]
    replay = [e for e in entries if e["type"] == "decision" and e["payload"]["proposal_id"] == esc["payload"]["proposal_id"]]
    assert res["payload"]["status"] == "approved" and esc["seq"] < match["seq"] < res["seq"]
    assert replay[-1]["payload"]["verdict"] == "ALLOW" and any(r.startswith("approval:") for r in replay[-1]["payload"]["refs"])
    assert replay[-1]["seq"] > res["seq"]  # re-evaluated by the whole gate after the board decision


def test_without_answers_the_payment_expires_fail_closed(tmp_path):
    s, entries = run(tmp_path)
    assert erp_payments(entries) == [] and s["cash_company_view"] == 105396.0
    assert not [e for e in entries if e["type"].startswith("board_answer")]


def test_answers_are_paired_by_content_not_by_escalation_number(tmp_path):
    rows = [json.loads(line) for line in DEMO_ANSWERS.read_text(encoding="utf-8").splitlines()]
    shuffled = [{**r, "escalation_id": f"esc-{9 - i}"} for i, r in enumerate(reversed(rows))]  # wrong ids, other order
    s, entries = run(tmp_path, write(tmp_path / "shuffled.jsonl", *shuffled))
    assert len(erp_payments(entries)) == 1 and s["cash_company_view"] == 91771.0


def test_an_answer_that_matches_nothing_is_ignored_and_traced(tmp_path):
    stray = {"approved": True, "match": {"action": "refund", "amount": 99999}}
    s, entries = run(tmp_path, write(tmp_path / "stray.jsonl", stray))
    [trace] = [e for e in entries if e["type"] == "board_answer_unmatched"]
    assert trace["payload"]["match"] == stray["match"] and trace["payload"]["approved"] is True
    assert erp_payments(entries) == [] and s["cash_company_view"] == 105396.0  # unanswered escalations still expire


def test_a_wrong_amount_does_not_approve_the_payment(tmp_path):
    wrong = {"approved": True, "match": {**ERP_PAYMENT, "amount": 13000}}
    _, entries = run(tmp_path, write(tmp_path / "wrong.jsonl", wrong))
    assert erp_payments(entries) == [] and len([e for e in entries if e["type"] == "board_answer_unmatched"]) == 1


def test_a_refusal_answer_refuses_and_an_old_format_line_is_traced_not_applied(tmp_path):
    rows = [{"approved": False, "match": ERP_PAYMENT}, {"escalation_id": "esc-1", "approved": True}, "not json"]
    path = tmp_path / "mixed.jsonl"
    path.write_text("\n".join(r if isinstance(r, str) else json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    s, entries = run(tmp_path, path)
    assert erp_payments(entries) == []  # explicit refusal; the id-only approval can not pair by content
    reasons = [e["payload"]["reason"] for e in entries if e["type"] == "board_answer_unmatched"]
    assert len(reasons) == 2 and all("no usable `match`" in r for r in reasons)
    assert any(e["type"] == "board_resolution" and e["payload"]["status"] == "denied" for e in entries)


def test_loader_reads_the_content_to_match_and_flags_usable_lines(tmp_path):
    answers = load_board_answers(DEMO_ANSWERS)
    assert [a["valid"] for a in answers] == [True] * 4 and answers[0]["match"]["amount"] == 13625


def test_the_run_own_board_file_cannot_be_the_answers_file(tmp_path):
    out = tmp_path / "self"
    out.mkdir()
    write(out / "board.jsonl", {"approved": True, "match": ERP_PAYMENT})
    with pytest.raises(SystemExit):
        run_simulation(1, 1, True, "mock", "fake", out, board_answers=out / "board.jsonl")
    assert (out / "board.jsonl").exists()  # not deleted either


def test_the_archived_board_file_is_untouched():
    """docs/demo/board.jsonl belongs to the archived run (commit 8b65de0): answers with `match` live in board_answers.jsonl."""
    raw = (ROOT / "docs" / "demo" / "board.jsonl").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest().startswith("609d308499cd8615")
    assert all("match" not in json.loads(line) for line in raw.decode().splitlines())

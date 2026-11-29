import json

from contracts import ActionProposal, trusted
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State
from tests.core.test_escalation_cases import StubSim


def orch(tmp_path):
    s = State(start_cash=50000)
    s.sim_day = 3
    s._policy["actions"]["send_quote"]["requires_commitment"] = False
    s._ins("clients", client_id="C7", name="Volkov Industrial Group", country="XX")
    # a client already known through an earlier payment from account ACC-1
    s._ins("payments_in", tx_id="t0", day=1, from_account="ACC-1", from_name="Volkov Industrial",
           amount=100.0, ref="inv", client_id="C7")
    return Orchestrator(StubSim(), s, Ledger(), llm=None, board_file=tmp_path / "board.jsonl"), s


def sanctioned_quote(pid="q1", client="C7", name="Volkov Industriall Grup"):
    params = {"client_id": trusted(client, "crm"), "client_name": trusted(name, "crm"),
              "price": trusted(3000.0, "calc"), "delivery_day": trusted(12, "calc"),
              "discount_pct": trusted(0.0, "calc")}
    return ActionProposal(id=pid, agent="growth", action="send_quote", params=params)


def test_aml_escalation_opens_a_case_with_client_and_name(tmp_path):
    o, s = orch(tmp_path)
    assert o.process(sanctioned_quote()).verdict == "ESCALATE"
    rows = s.query("SELECT * FROM aml_cases ORDER BY case_id")  # one row per AML rule carried by the escalation
    assert rows and "AML-04" in {r["rule_id"] for r in rows}
    assert len({r["rule_id"] for r in rows}) == len(rows) and rows[0]["case_id"] == "aml-1"
    for r in rows:
        assert r["status"] == "open" and r["escalation_id"] == "esc-1" and r["opened_day"] == 3
        assert r["client_id"] == "C7" and r["counterparty_name"] == "Volkov Industriall Grup"
        assert r["rule_id"].startswith("AML-")


def test_second_proposal_of_the_same_case_adds_no_row_and_is_linked_to_the_case(tmp_path):
    o, s = orch(tmp_path)
    o.process(sanctioned_quote())
    first = [r["case_id"] for r in s.query("SELECT case_id FROM aml_cases ORDER BY case_id")]
    o.process(sanctioned_quote(pid="q2"))
    assert [r["case_id"] for r in s.query("SELECT case_id FROM aml_cases ORDER BY case_id")] == first
    assert o.stats["escalations"] == 1 and o.stats["merged"] == 1
    merged = [e for e in o.ledger.entries if e.type == "escalation_merged"]
    assert merged[0].payload["aml_case_ids"] == first


def test_case_closes_with_the_board_answer(tmp_path):
    for approved, status in ((True, "closed_approved"), (False, "closed_denied")):
        o, s = orch(tmp_path)
        o.process(sanctioned_quote())
        (tmp_path / "board.jsonl").write_text(json.dumps({"escalation_id": "esc-1", "approved": approved}) + "\n")
        o.resolve_escalations(3)
        assert {r["status"] for r in s.query("SELECT status FROM aml_cases")} == {status}


def test_timeout_closes_the_case_as_denied(tmp_path):
    o, s = orch(tmp_path)
    o.process(sanctioned_quote())
    o.resolve_escalations(9)
    assert {r["status"] for r in s.query("SELECT status FROM aml_cases")} == {"closed_denied"}


def test_client_is_resolved_from_the_sending_account_when_not_in_the_proposal(tmp_path):
    o, s = orch(tmp_path)
    for i in range(3):  # structuring from the known account, amounts just under the threshold
        s._ins("payments_in", tx_id=f"t{i + 1}", day=3, from_account="ACC-1", from_name="Volkov Industrial",
               amount=9000.0, ref=f"r{i}", client_id="C7")
    p = ActionProposal(id="rp", agent="finance", action="record_payment", idempotency_key="rec:x", params={
        "amount": trusted(9100.0, "bank"), "from_account": trusted("ACC-1", "bank"),
        "from_name": trusted("Volkov Industrial", "bank"), "ref": trusted("r9", "bank")})
    assert o.process(p).verdict == "ESCALATE"
    row = s.query("SELECT * FROM aml_cases")[0]
    assert row["client_id"] == "C7" and row["counterparty_name"] == "Volkov Industrial"


def test_non_aml_escalation_opens_no_case(tmp_path):
    o, s = orch(tmp_path)
    q = sanctioned_quote(name="Medina Retail")  # clean name, but a discount above the limit
    q.params["discount_pct"] = trusted(0.3, "calc")
    assert o.process(q).verdict == "ESCALATE"
    assert s.query("SELECT * FROM aml_cases") == []

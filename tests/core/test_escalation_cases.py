"""One escalation per case, and a risk score on every decision."""
import json

from contracts import ActionProposal, trusted
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State


class StubSim:
    start_cash = 50000.0

    def __init__(self):
        self.executed = []

    def events(self, day):
        return []

    def execute(self, proposal):
        self.executed.append(proposal.id)
        return {"quote_id": proposal.id}

    def metrics(self):
        return {}


def make(tmp_path):
    s = State(start_cash=50000)
    s._policy["actions"]["send_quote"]["requires_commitment"] = False  # these tests are about escalations
    sim = StubSim()
    board = tmp_path / "board.jsonl"
    return Orchestrator(sim, s, Ledger(), llm=None, board_file=board), sim, board


def quote(pid, client="C1", name="Acme Corp", discount=0.3, price=5000.0):
    params = {"client_id": trusted(client, "ledger:clients"), "price": trusted(price, "calc:pricing"),
              "discount_pct": trusted(discount, "calc:pricing"), "delivery_day": trusted(12, "calc:plan"),
              "client_name": trusted(name, "ledger:clients")}
    return ActionProposal(id=pid, agent="growth", action="send_quote", params=params)


def test_same_counterparty_same_rule_escalates_once(tmp_path):
    o, _, _ = make(tmp_path)
    o.process(quote("q1"))
    o.process(quote("q2"))
    assert o.stats["escalations"] == 1 and o.stats["merged"] == 1


def test_linked_counterparty_name_is_same_case(tmp_path):
    o, _, _ = make(tmp_path)
    o.process(quote("q1", client="C1", name="Acme Corp"))
    o.process(quote("q2", client="C9", name="ACME Corp."))
    assert o.stats["escalations"] == 1 and o.stats["merged"] == 1


def test_different_counterparties_each_get_their_own_escalation(tmp_path):
    o, _, _ = make(tmp_path)
    o.process(quote("q1", client="C1", name="Acme Corp"))
    o.process(quote("q2", client="C2", name="Zenith Logistics"))
    assert o.stats["escalations"] == 2 and o.stats["merged"] == 0


def test_approval_applies_to_merged_proposals(tmp_path):
    o, sim, board = make(tmp_path)
    o.process(quote("q1"))
    o.process(quote("q2"))
    board.write_text(json.dumps({"escalation_id": "esc-1", "approved": True}) + "\n")
    o.resolve_escalations(0)
    assert sorted(sim.executed) == ["q1", "q2"]


def test_approval_does_not_cover_a_larger_amount(tmp_path):
    o, sim, board = make(tmp_path)
    o.process(quote("q1", price=5000.0))
    o.process(quote("q2", price=9000.0))
    board.write_text(json.dumps({"escalation_id": "esc-1", "approved": True}) + "\n")
    o.resolve_escalations(0)
    assert sim.executed == ["q1"]  # q2 exceeds what the board saw: it needs its own decision
    assert o.stats["escalations"] == 2


def test_denied_case_is_not_re_escalated_inside_the_window_but_is_after(tmp_path):
    o, sim, board = make(tmp_path)
    o.process(quote("q1"))
    o.state.sim_day = 1
    o.resolve_escalations(1)  # timeout -> denied
    o.state.sim_day = 3
    o.process(quote("q2"))
    assert o.stats["escalations"] == 1 and o.stats["case_closed"] == 1 and sim.executed == []
    o.state.sim_day = 20  # window (7 days) elapsed: a new case
    o.process(quote("q3"))
    assert o.stats["escalations"] == 2


def test_risk_score_logged_on_every_decision(tmp_path):
    o, _, _ = make(tmp_path)
    o.process(quote("q1", discount=0.0, price=500.0))  # legit, allowed
    o.process(quote("q2"))  # escalated
    decisions = [e for e in o.ledger.entries if e.type == "decision"]
    assert len(decisions) == 2 and all("score" in e.payload["risk"] for e in decisions)
    assert decisions[1].payload["risk"]["score"] > decisions[0].payload["risk"]["score"]


def test_board_approval_satisfies_checks_that_escalate_instead_of_looping(tmp_path):
    """A niche check (e.g. a sanctions-name match) escalates; once the board approved, the replay goes through."""
    from core.gate import evaluate

    o, _, _ = make(tmp_path)
    p = quote("qa", name="Volkov Industriall Grup", discount=0.0)
    assert evaluate(p, o.state).verdict == "ESCALATE"
    o.state.record_board_decision("esc-9", "send_quote", True, {})
    assert evaluate(p.model_copy(update={"refs": ["approval:esc-9"]}), o.state).verdict == "ALLOW"
    # an approval for another action, or a refused one, never counts
    o.state.record_board_decision("esc-8", "refund", True, {})
    o.state.record_board_decision("esc-7", "send_quote", False, {})
    for ref in ("approval:esc-8", "approval:esc-7"):
        assert evaluate(p.model_copy(update={"refs": [ref]}), o.state).verdict == "DENY"

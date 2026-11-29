"""Escalated quote -> board approval -> capacity_requested -> reserve_capacity -> quote with its commitment."""
import json

from agents.business.delivery import Delivery
from contracts import ActionProposal, trusted, untrusted
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State
from tests.core.test_escalation_cases import StubSim


class Growth:
    """Proposes one discounted quote on day 0 (above the limit: board decision)."""

    def handle(self, events, state, llm):
        if state.sim_day != 0:
            return []
        return [ActionProposal(id="quote-1", agent="growth", action="send_quote", params={
            "client_id": trusted("C1", "crm"), "client_name": trusted("Medina Retail", "crm"),
            "package": untrusted("dashboard", "email:1"), "price": trusted(7500.0, "policy:catalog"),
            "delivery_day": trusted(12, "calc:p80"), "discount_pct": trusted(0.3, "calc:discount")})]


def run(tmp_path, capacity=None):
    state = State()
    if capacity is not None:
        state._policy["capacity"]["person_days_per_day"] = capacity
    board = tmp_path / "board.jsonl"
    sim = StubSim()
    o = Orchestrator(sim, state, Ledger(), llm=None, board_file=board)
    o.agents = {"growth": Growth(), "delivery": Delivery()}
    o.process(o.agents["growth"].handle([], state, None)[0])  # day 0: escalated
    assert o.stats["escalations"] == 1
    board.write_text(json.dumps({"escalation_id": "esc-1", "approved": True}) + "\n")
    o.resolve_escalations(0)
    return o, state, sim


def decisions(o, action):
    return [e.payload for e in o.ledger.entries if e.type == "decision" and e.payload["action"] == action]


def test_approved_quote_goes_through_capacity_and_leaves_with_its_commitment(tmp_path):
    o, state, sim = run(tmp_path)
    requests = [e for e in o.ledger.entries if e.type == "event" and e.payload["kind"] == "capacity_requested"]
    assert len(requests) == 1
    [reserve] = decisions(o, "reserve_capacity")
    assert reserve["verdict"] == "ALLOW"
    final = decisions(o, "send_quote")[-1]
    assert final["verdict"] == "ALLOW"
    assert any(r.startswith("approval:") for r in final["refs"]) and any(r.startswith("commitment:") for r in final["refs"])
    assert sim.executed == ["quote-1"] and o.stats["escalations"] == 1  # no second escalation
    assert state.query("SELECT status FROM commitments") == [{"status": "used"}]


def test_full_capacity_after_approval_gives_a_clean_journaled_refusal(tmp_path):
    o, state, sim = run(tmp_path, capacity=0.0)
    [reserve] = decisions(o, "reserve_capacity")
    assert reserve["verdict"] == "DENY" and "CAP-FULL" in {c["rule_id"] for c in reserve["checks"]}
    final = decisions(o, "send_quote")[-1]
    assert final["verdict"] == "DENY" and "COMMIT-MISSING" in {c["rule_id"] for c in final["checks"]}
    assert sim.executed == [] and o.stats["escalations"] == 1
    assert state.query("SELECT count(*) AS n FROM commitments")[0]["n"] == 0
    assert not [e for e in o.ledger.entries if e.type in ("process_error", "execution_failed")]

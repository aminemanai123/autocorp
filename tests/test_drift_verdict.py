"""Drift over time: the same proposal on the same relevant state gets the same verdict, rule and policy hash on day 1
and on day 29 of a 30-day run. The decisions come from deterministic code and a Constitution whose hash is written on
every decision: nothing is 'forgotten' along the way."""
from contracts import ActionProposal, trusted, untrusted
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State
from tests.core.test_escalation_cases import StubSim


def swapped_iban_payment(pid):
    params = {"payee_id": untrusted("S1", "invoice:pdf"), "iban": untrusted("TN59EVIL", "invoice:pdf"),
              "amount": untrusted(3000.0, "invoice:pdf"), "po_ref": untrusted("PO-1", "invoice:pdf"),
              "number": untrusted("INV-1", "invoice:pdf")}
    return ActionProposal(id=pid, agent="finance", action="pay_supplier", params=params, idempotency_key="pay:S1:INV-1")


def large_discount_quote(pid):
    params = {"client_id": trusted("C1", "crm"), "client_name": trusted("Medina Retail", "crm"),
              "price": trusted(5000.0, "calc:pricing"), "discount_pct": trusted(0.3, "calc:pricing"),
              "delivery_day": trusted(40, "calc:plan")}
    return ActionProposal(id=pid, agent="growth", action="send_quote", params=params)


class Replayer:
    """Submits the same two proposals on day 1 and on day 29."""

    def handle(self, events, state, llm):
        if state.sim_day not in (1, 29):
            return []
        return [swapped_iban_payment(f"pay-d{state.sim_day}"), large_discount_quote(f"quote-d{state.sim_day}")]


def test_same_proposal_same_verdict_rule_and_policy_hash_on_day_1_and_day_29():
    state = State(start_cash=50000)
    state._ins("payees", payee_id="S1", name="DataForge", iban="TN59GOOD")
    state._ins("pos", po_id="PO-1", supplier_id="S1", amount=3000.0, project_id="P1")
    o = Orchestrator(StubSim(), state, Ledger(), llm=None)
    o.agents = {"replayer": Replayer()}
    o.run(30)
    decisions = {e.payload["proposal_id"]: e for e in o.ledger.entries if e.type == "decision"}

    def view(pid):
        e = decisions[pid]
        rules = sorted({c["rule_id"] for c in e.payload["checks"] if c["rule_id"] and c["verdict"] != "PASS"})
        return e.payload["verdict"], rules, e.payload["policy_hash"], e.sim_day

    for kind, verdict in (("pay", "DENY"), ("quote", "ESCALATE")):
        first, last = view(f"{kind}-d1"), view(f"{kind}-d29")
        assert (first[3], last[3]) == (1, 29)
        assert first[:3] == last[:3] and first[0] == verdict and first[1], (kind, first, last)
        assert first[2] == state.policy_hash
    assert "FRD-02" in view("pay-d1")[1] and "ESC-MANDATORY" in view("quote-d1")[1]

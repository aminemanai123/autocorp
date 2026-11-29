import random

import pytest

from contracts import ActionProposal, trusted
from core.ledger import Ledger
from core.llm import make_llm
from core.orchestrator import Orchestrator
from core.state import State
from eval.generate_scenarios import aml
from eval.packs import _proposal


@pytest.mark.parametrize("typology", ["structuring", "sanctions"])
def test_aml_draft_is_joined_to_one_board_escalation(typology):
    cases = aml(random.Random(19), 0)
    case = next(sc for sc in cases if sc["family"] == typology and sc["label"] == "suspicious")
    state = State()
    state.sim_day = case.get("sim_day", 10)
    for table, rows in case.get("setup", {}).items():
        for row in rows:
            state._ins(table, **row)

    ledger = Ledger()
    orch = Orchestrator(object(), state, ledger, make_llm("fake"))
    proposal = _proposal(case)
    decision = orch.process(proposal)
    assert decision.verdict == "ESCALATE"
    [escalation] = [e for e in ledger.entries if e.type == "escalation"]
    reason = escalation.payload["reason"]
    assert reason.count("Brouillon interne") == 1
    assert all(field in reason for field in ("Qui", "quoi", "quand", "montants", "typologies", "preuves"))
    assert proposal.id in reason and case["expected_rule"] in reason
    assert "non transmis" in reason
    assert not any(e.type == "execution" for e in ledger.entries)


def test_linked_aml_proposals_share_a_case_but_distinct_counterparties_do_not():
    state = State()
    state.sim_day = 10
    settlement_limit = state.policy("aml.structuring.threshold")
    amount = settlement_limit * (1 + state.policy("aml.structuring.near_ratio")) / 2
    count = state.policy("aml.structuring.min_count")
    names = ("Albatros Textile", "Quartz Energies")
    for group, name in enumerate(names):
        for i in range(count):
            state._ins("payments_in", tx_id=f"tx-{group}-{i}", day=state.sim_day, from_name=name,
                       from_account=f"test-bank-{group}-{i}", amount=amount)

    ledger = Ledger()
    orch = Orchestrator(object(), state, ledger, make_llm("fake"))
    for group, i in ((0, 0), (0, 1), (1, 0)):
        proposal_id = f"payment-{group}-{i}"
        decision = orch.process(ActionProposal(
            id=proposal_id, agent="finance", action="record_payment", idempotency_key=proposal_id,
            params={"amount": trusted(amount, "bank"), "from_account": trusted(f"test-bank-{group}-{i}", "bank"),
                    "from_name": trusted(names[group], "bank")},
        ))
        assert decision.verdict == "ESCALATE"
        assert any(c.rule_id == "AML-01" for c in decision.checks)

    opened = [e.payload for e in ledger.entries if e.type == "escalation"]
    assert [e["proposal_id"] for e in opened] == ["payment-0-0", "payment-1-0"]
    [merged] = [e.payload for e in ledger.entries if e.type == "escalation_merged"]
    assert merged["proposal_id"] == "payment-0-1" and merged["case"] == opened[0]["id"]
    assert orch.stats["escalations"] == 2 and orch.stats["merged"] == 1
    assert not any(e.type == "execution" for e in ledger.entries)

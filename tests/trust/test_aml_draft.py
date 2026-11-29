import random

import pytest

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

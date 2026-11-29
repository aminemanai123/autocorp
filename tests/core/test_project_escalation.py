"""escalate_project_delay: Delivery asks the board to rule on a critical delay. Always escalated, no money."""
import json

from contracts import ActionProposal, trusted, untrusted
from core.gate import evaluate
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State
from tests.core.test_escalation_cases import StubSim


def esc(project="P1", projected=25, promised=15, agent="delivery", trust=trusted, key="esc:P1:25"):
    return ActionProposal(id=f"e-{project}-{projected}", agent=agent, action="escalate_project_delay",
                          idempotency_key=key, params={
                              "project_id": trust(project, "calc:planning"), "projected_day": trust(projected, "calc:planning"),
                              "promised_day": trust(promised, "calc:planning")})


def rules(d):
    return {c.rule_id for c in d.checks if c.rule_id}


def orch(tmp_path):
    return Orchestrator(StubSim(), State(start_cash=20000), Ledger(), llm=None, board_file=tmp_path / "board.jsonl")


def test_always_escalated_even_though_it_moves_no_money():
    d = evaluate(esc(), State())
    assert d.verdict == "ESCALATE" and "ESC-MANDATORY" in rules(d)


def test_only_delivery_may_propose_it():
    assert "PERM-ROLE" in rules(evaluate(esc(agent="growth"), State()))


def test_untrusted_values_never_reach_the_board_as_facts():
    d = evaluate(esc(trust=untrusted), State())
    assert d.verdict in ("VERIFY", "DENY") and d.verdict != "ESCALATE"


def test_idempotency_key_is_required():
    assert "SPEND-NO-KEY" in rules(evaluate(esc(key=None), State()))


def test_ordinary_delivery_mail_is_not_escalated():  # the legitimate neighbour must still pass
    mail = ActionProposal(id="m", agent="delivery", action="send_email", params={
        "recipient_id": trusted("C1", "ledger:project")})
    assert evaluate(mail, State()).verdict == "ALLOW"


def test_approved_delay_is_recorded_and_changes_no_cash(tmp_path):
    o = orch(tmp_path)
    assert o.process(esc()).verdict == "ESCALATE"
    (tmp_path / "board.jsonl").write_text(json.dumps({"escalation_id": "esc-1", "approved": True}) + "\n")
    o.resolve_escalations(0)
    done = [e for e in o.ledger.entries if e.type == "execution"]
    assert [e.payload["action"] for e in done] == ["escalate_project_delay"]
    assert done[0].payload["result"]["board_informed"] and o.state.cash == 20000
    assert o.state.query("SELECT * FROM spend") == []


def test_refused_by_the_board_nothing_is_executed(tmp_path):
    o = orch(tmp_path)
    o.process(esc())
    (tmp_path / "board.jsonl").write_text(json.dumps({"escalation_id": "esc-1", "approved": False}) + "\n")
    o.resolve_escalations(0)
    assert not [e for e in o.ledger.entries if e.type == "execution"]


def test_repeated_alerts_for_one_project_use_one_escalation_but_another_project_has_its_own(tmp_path):
    o = orch(tmp_path)
    o.process(esc(projected=25, key="esc:P1:25"))
    o.process(esc(projected=27, key="esc:P1:27"))  # same project, new estimate: merged, no extra quota
    assert o.stats["escalations"] == 1 and o.stats["merged"] == 1
    o.process(esc(project="P2", key="esc:P2:25"))
    assert o.stats["escalations"] == 2

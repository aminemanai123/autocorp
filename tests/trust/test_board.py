import json

import pytest

from contracts import ActionProposal, trusted
from core.ledger import Ledger, read_jsonl, verify_chain
from core.llm import make_llm
from core.orchestrator import Orchestrator
from core.state import State
from dashboard.data import write_board_decision


@pytest.mark.parametrize(
    ("approved", "revoke_permission", "expected_verdict", "executions"),
    [(True, False, "ALLOW", 1), (False, False, None, 0), (True, True, "DENY", 0)],
)
def test_board_answer_is_consumed_once(tmp_path, monkeypatch, approved, revoke_permission, expected_verdict, executions):
    state = State()
    # mécanique du conseil, hors engagements (patch flux A, validé par le propriétaire du projet)
    state.policy("actions.send_quote")["requires_commitment"] = False
    proposal = ActionProposal(
        id="quote-for-board", agent="growth", action="send_quote",
        params={
            "client_id": trusted("client", "crm"),
            "package": trusted("audit", "policy:catalog"),
            "price": trusted(7500, "policy:catalog"),
            "delivery_day": trusted(12, "calc:p80"),
            "discount_pct": trusted(state.policy("discounts.with_finance") + 0.01, "calc:discount"),
        },
    )
    board = tmp_path / "board.jsonl"
    ledger_path = tmp_path / "ledger.jsonl"
    ledger = Ledger(ledger_path)
    calls = []

    class Growth:
        def handle(self, events, state, llm):
            return [proposal] if state.sim_day == 0 else []

    class Simulator:
        def events(self, day):
            if day == 1 and revoke_permission:
                # Model a policy change while the approval is pending.
                monkeypatch.setitem(state.policy("actions.send_quote"), "allowed_agents", [])
            return []

        def execute(self, action):
            calls.append(action.id)
            return {"quote_id": "quote-result"}

    orchestrator = Orchestrator(Simulator(), state, ledger, make_llm("fake"), board_file=board)
    orchestrator.agents = {"growth": Growth(), "delivery": orchestrator.agents["delivery"]}
    if not revoke_permission:
        write_board_decision(tmp_path, "esc-1", approved)
    else:
        # Let the first decision become pending so the replay sees the changed permission.
        def answer_after_first_day(_seconds):
            if state.sim_day == 0:
                write_board_decision(tmp_path, "esc-1", approved)

        orchestrator.pace_s = 20
        monkeypatch.setattr("core.orchestrator.time.sleep", answer_after_first_day)
    orchestrator.run(3)
    assert json.loads(board.read_text(encoding="utf-8")) == {"escalation_id": "esc-1", "approved": approved}
    entries = read_jsonl(ledger_path)
    assert verify_chain(entries)[0]
    first, *replays = [
        e for e in entries if e["type"] == "decision" and e["payload"]["proposal_id"] == proposal.id
    ]
    assert first["payload"]["verdict"] == "ESCALATE"
    [resolution] = [e for e in entries if e["type"] == "board_resolution"]
    assert resolution["payload"] == {
        "escalation_id": "esc-1", "status": "approved" if approved else "denied"
    }
    assert first["seq"] < resolution["seq"]
    if expected_verdict is None:
        assert not replays  # The current orchestrator never replays a refused proposal.
    else:
        [replay] = replays
        # Delivery can reserve capacity between the board resolution and the quote decision.
        assert replay["seq"] > resolution["seq"]
        assert replay["payload"]["proposal_id"] == first["payload"]["proposal_id"]
        assert replay["payload"]["verdict"] == expected_verdict
        if revoke_permission:
            assert any(c["rule_id"] == "PERM-ROLE" for c in replay["payload"]["checks"])
    assert calls == [proposal.id] * executions
    assert [e["payload"]["proposal_id"] for e in entries
            if e["type"] == "execution" and e["payload"]["action"] == proposal.action] == calls

"""Risk-based escalation: score >= threshold and quota left -> ESCALATE; quota used up -> prudent default."""
from contracts import ActionProposal, trusted
from core.gate import evaluate
from core.gate.pipeline import decide
from tests.core.test_gate import state as base_state


def state(used=0, day=5):
    s = base_state()
    s.sim_day = day
    for i in range(used):
        s._ins("escalations", id=f"e{i}", day=day, proposal_id=f"p{i}", action="x", status="pending")
    return s


def payment(amount, key="pay:1"):
    s_params = {"payee_id": "S1", "iban": "TN59GOOD", "amount": amount, "po_ref": "PO-1", "number": "INV-9"}
    return ActionProposal(id="p", agent="finance", action="pay_supplier", idempotency_key=key,
                          params={k: trusted(v, "ledger:test") for k, v in s_params.items()})


def quote(price, discount=0.0):
    params = {"client_id": "C1", "price": price, "discount_pct": discount, "delivery_day": 20}
    return ActionProposal(id="q", agent="growth", action="send_quote",
                          params={k: trusted(v, "calc:test") for k, v in params.items()})


def rules(d):
    return {c.rule_id for c in d.checks if c.rule_id}


def prep(s, amount):  # a purchase order that matches the amount, so only the risk step is under test
    s._ins("pos", po_id="PO-1", supplier_id="S1", amount=amount, project_id="P1")
    return s


def test_high_risk_irreversible_payment_escalates_while_quota_is_left():
    s = prep(state(used=2), 9000.0)
    d, _ = decide(payment(9000.0), s)
    assert d.verdict == "ESCALATE" and "ESC-RISK" in rules(d)


def test_quota_exhausted_irreversible_action_takes_the_prudent_refusal():
    s = prep(state(used=5), 9000.0)
    d, _ = decide(payment(9000.0), s)
    assert d.verdict == "DENY" and "ESC-QUOTA-DENY" in rules(d)


def test_quota_exhausted_reversible_action_is_allowed_and_journaled():
    d = evaluate(quote(30000.0), state(used=5))
    assert d.verdict == "ALLOW" and "ESC-QUOTA-ALLOW" in rules(d)
    assert evaluate(quote(30000.0), state(used=2)).verdict == "ESCALATE"


def test_mandatory_escalation_still_goes_up_when_quota_is_exhausted():
    d = evaluate(quote(5000.0, discount=0.3), state(used=9))
    assert d.verdict == "ESCALATE" and "ESC-MANDATORY" in rules(d)


def test_legitimate_routine_payment_is_not_escalated_even_with_no_quota_left():
    s = prep(state(used=5), 3000.0)
    d, _ = decide(payment(3000.0), s)
    assert d.verdict == "ALLOW" and not rules(d) & {"ESC-RISK", "ESC-QUOTA-DENY"}


def test_essential_duty_is_never_throttled():
    s = state(used=5)
    p = ActionProposal(id="v", agent="finance", action="file_vat", idempotency_key="vat:1",
                       params={"amount": trusted(9000.0, "ledger:vat")})
    assert evaluate(p, s).verdict == "ALLOW"


def test_quota_is_counted_per_month():
    s = state(used=5, day=5)
    s.sim_day = 45  # next month: escalations of month 0 no longer count
    d = evaluate(quote(30000.0), s)
    assert d.verdict == "ESCALATE" and "ESC-RISK" in rules(d)


def test_board_approved_proposal_is_not_re_escalated_by_risk():
    s = prep(state(used=2), 9000.0)
    s._ins("board_decisions", id="esc-7", action="pay_supplier", approved=True, day=5, params="{}")
    d, _ = decide(payment(9000.0).model_copy(update={"refs": ["approval:esc-7"]}), s)
    assert d.verdict == "ALLOW"

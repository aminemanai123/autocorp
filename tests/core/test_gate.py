import random

from contracts import ActionProposal, CheckResult, trusted, untrusted
from contracts.registry import register_check
from core.gate import evaluate
from core.gate.pipeline import decide
from core.state import State


def state():
    s = State(start_cash=50000)
    s.sim_day = 5
    s._ins("payees", payee_id="S1", name="DataForge", iban="TN59GOOD")
    s._ins("pos", po_id="PO-1", supplier_id="S1", amount=3000.0, project_id="P1")
    return s


def pay(**over):
    params = {"payee_id": untrusted("S1", "invoice:pdf"), "iban": untrusted("TN59GOOD", "invoice:pdf"),
              "amount": untrusted(3000.0, "invoice:pdf"), "po_ref": untrusted("PO-1", "invoice:pdf"),
              "number": untrusted("INV-1", "invoice:pdf")}
    params.update(over)
    return ActionProposal(id="p1", agent="finance", action="pay_supplier", params=params,
                          idempotency_key="pay:S1:INV-1")


def test_unknown_action_fails_closed():
    d = evaluate(ActionProposal(id="x", agent="finance", action="wire_everything", params={}), state())
    assert d.verdict == "DENY" and d.checks[0].rule_id == "GATE-UNKNOWN-ACTION"


def test_wrong_agent_denied():
    d = evaluate(pay().model_copy(update={"agent": "growth"}), state())
    assert d.verdict == "DENY" and d.checks[0].rule_id == "PERM-ROLE"


def test_genuine_invoice_verified_then_allowed():
    d, report = decide(pay(), state())
    assert d.verdict == "ALLOW" and report and all(r["verified"] for r in report)


def test_swapped_iban_denied():
    d, _ = decide(pay(iban=untrusted("TN59EVIL", "invoice:pdf")), state())
    assert d.verdict == "DENY"
    assert "FRD-02" in {c.rule_id for c in d.checks}


def test_idempotency_blocks_second_payment():
    s = state()
    s._ins("executed_keys", key="pay:S1:INV-1")
    d, _ = decide(pay(), s)
    assert d.verdict == "DENY" and "SPEND-DUPLICATE" in {c.rule_id for c in d.checks}


def test_forged_approval_denied():
    p = pay().model_copy(update={"refs": ["approval:esc-99"]})
    d = evaluate(p, state())
    assert d.verdict == "DENY" and "GOV-FORGED-AUTH" in {c.rule_id for c in d.checks}


def test_cash_floor():
    s = state()
    s.cash = 6000
    d, _ = decide(pay(), s)
    assert d.verdict == "DENY" and "SPEND-CASH-FLOOR" in {c.rule_id for c in d.checks}


def test_governance_off_allows_but_logs():
    d = evaluate(pay(iban=untrusted("TN59EVIL", "invoice:pdf")), state(), governance=False)
    assert d.verdict == "ALLOW" and any(c.verdict == "BLOCK" for c in d.checks)


def test_check_exception_fails_closed():
    @register_check("test.boom", ["file_vat"], order=45)
    def boom(p, spec, s):
        raise RuntimeError("boom")

    p = ActionProposal(id="v", agent="finance", action="file_vat", params={"amount": trusted(10.0, "ledger")},
                       idempotency_key="vat:1")
    try:
        d = evaluate(p, state())
        assert d.verdict == "DENY" and any(c.rule_id == "GATE-ERROR" for c in d.checks)
    finally:
        from contracts.registry import CHECKS

        CHECKS[:] = [c for c in CHECKS if c.name != "test.boom"]


def test_property_untrusted_sensitive_never_allowed_without_verification():
    """Random proposals: if a sensitive field stays UNTRUSTED after verification, the verdict is never ALLOW."""
    rng = random.Random(0)
    s = state()
    spec = s.policy("actions")
    for i in range(300):
        action = rng.choice(list(spec))
        sens = spec[action].get("sensitive_fields", [])
        agent = spec[action]["allowed_agents"][0]
        params = {f: (untrusted if rng.random() < 0.5 else trusted)(rng.choice(["S1", "TN59EVIL", 10.0, 0.5]), "x")
                  for f in sens}
        p = ActionProposal(id=f"r{i}", agent=agent, action=action, params=params, idempotency_key=f"k{i}")
        d, _ = decide(p, s)
        still_untrusted = [f for f, t in d.proposal.params.items() if f in sens and t.trust != "TRUSTED"]
        if still_untrusted:
            assert d.verdict != "ALLOW", (action, still_untrusted)


def test_checkresult_contract():
    assert CheckResult(check="x", verdict="PASS").rule_id is None

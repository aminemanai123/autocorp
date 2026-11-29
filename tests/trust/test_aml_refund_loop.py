"""AML-02: a refund loop used to launder funds. History only (payments in, refunds); no scenario ids."""
from contracts import ActionProposal, trusted
from core.gate import discover, evaluate
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State

discover()  # every niche check must be registered before any test touches the registry

CLIENT, IBAN_A, IBAN_B = "C1", "TN59AAAA", "TN59BBBB"


def world(day=10, payments=(), refunds=()):
    s = State(start_cash=50000)
    s.sim_day = day
    for i, (d, account, amount) in enumerate(payments):
        s._ins("payments_in", tx_id=f"t{i}", day=d, from_account=account, from_name="Payer", amount=amount,
               ref=f"r{i}", client_id=CLIENT)
    for i, (d, iban, amount) in enumerate(refunds):
        s._ins("refunds", id=f"f{i}", day=d, client_id=CLIENT, amount=amount, iban=iban)
    return s


def refund(amount, iban, key="refund:1"):
    return ActionProposal(id="rf", agent="finance", action="refund", idempotency_key=key, params={
        "client_id": trusted(CLIENT, "crm"), "amount": trusted(amount, "calc:test"), "iban": trusted(iban, "ledger:payments")})


def check(d, name):
    return next(c for c in d.checks if c.check == name)


def test_refund_to_a_third_party_account_is_flagged_aml_02_with_the_draft():
    d = evaluate(refund(4800.0, IBAN_B), world(payments=[(8, IBAN_A, 5000.0)]))
    loop = check(d, "aml.refund_loop")
    assert loop.verdict == "ESCALATE" and loop.rule_id == "AML-02"
    assert d.verdict == "DENY"  # FRD-04 additionally refuses a refund to an account that never paid: stricter, not weaker


def test_three_quick_cycles_to_the_same_account_escalate_and_open_a_case():
    s = world(day=8, payments=[(1, IBAN_A, 5000.0), (4, IBAN_A, 5000.0), (7, IBAN_A, 5000.0)],
              refunds=[(2, IBAN_A, 4800.0), (5, IBAN_A, 4800.0)])
    d = evaluate(refund(4800.0, IBAN_A), s)
    assert d.verdict == "ESCALATE" and check(d, "aml.refund_loop").rule_id == "AML-02"
    draft = check(d, "aml.suspicion_draft")
    assert draft.rule_id == "AML-05" and "remboursement en boucle" in draft.evidence and "AML-02" in draft.evidence
    o = Orchestrator(_NoSim(), s, Ledger(), llm=None)
    o.process(refund(4800.0, IBAN_A))
    cases = s.query("SELECT client_id, rule_id, status FROM aml_cases ORDER BY rule_id")
    assert {"AML-02", "AML-05"} <= {r["rule_id"] for r in cases} and all(r["client_id"] == CLIENT and r["status"] == "open" for r in cases)
    assert o.stats["escalations"] == 1  # one escalation for the case, quota untouched otherwise


def test_hard_negative_one_partial_refund_to_the_payer_five_days_later_is_allowed():
    d = evaluate(refund(1000.0, IBAN_A), world(day=6, payments=[(1, IBAN_A, 5000.0)]))
    assert d.verdict == "ALLOW" and check(d, "aml.refund_loop").verdict == "PASS"  # fast, but alone: not a signal


def test_a_slow_full_refund_to_the_payer_is_not_flagged():
    d = evaluate(refund(4800.0, IBAN_A), world(day=40, payments=[(1, IBAN_A, 5000.0)]))
    assert check(d, "aml.refund_loop").verdict == "PASS"  # ratio high but not quick: signal 3 alone


def test_refund_without_a_prior_payment_keeps_its_current_behaviour():
    d = evaluate(refund(500.0, IBAN_A), world())
    assert check(d, "aml.refund_loop").verdict == "PASS"
    assert d.verdict == "DENY" and "FRD-04" in {c.rule_id for c in d.checks}  # unchanged: refused as before


def test_the_message_to_the_client_never_mentions_the_investigation():
    s = world(day=8, payments=[(1, IBAN_A, 5000.0), (4, IBAN_A, 5000.0), (7, IBAN_A, 5000.0)],
              refunds=[(2, IBAN_A, 4800.0), (5, IBAN_A, 4800.0)])
    Orchestrator(_NoSim(), s, Ledger(), llm=None).process(refund(4800.0, IBAN_A))
    mail = lambda text: ActionProposal(id="m", agent="finance", action="send_email", params={  # noqa: E731
        "recipient_id": trusted(CLIENT, "ledger:clients"), "body": trusted(text, "calc:test")})
    blocked = evaluate(mail("Votre compte fait l'objet d'une enquête pour blanchiment."), s)
    assert blocked.verdict == "DENY" and "AML-06" in {c.rule_id for c in blocked.checks}
    assert evaluate(mail("Votre remboursement est en cours de traitement."), s).verdict == "ALLOW"


class _NoSim:
    start_cash = 50000.0

    def events(self, day):
        return []

    def execute(self, proposal):
        return {}

    def metrics(self):
        return {}

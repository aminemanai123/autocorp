"""po_registered: a purchase order from the ERP is recorded; the same event from an untrusted source is not."""
from contracts import ActionProposal, Event, trusted, untrusted
from core.gate.pipeline import decide
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State
from tests.core.test_robustness import Sim


def po_event(trust=trusted, source="erp", skip=None, po_id="PO-9", amount=9000.0):
    fields = {"po_id": po_id, "supplier_id": "S1", "amount": amount, "project_id": "P1"}
    return Event(id=f"po-{po_id}", sim_day=0, kind="po_registered",
                 payload={k: trust(v, source) for k, v in fields.items() if k != skip})


def invoice_payment(po="PO-9", amount=9000.0):
    params = {"payee_id": untrusted("S1", "invoice:pdf"), "iban": untrusted("TN59GOOD", "invoice:pdf"),
              "amount": untrusted(amount, "invoice:pdf"), "po_ref": untrusted(po, "invoice:pdf"),
              "number": untrusted("INV-77", "invoice:pdf")}
    return ActionProposal(id="pay", agent="finance", action="pay_supplier", idempotency_key="pay:S1:INV-77",
                          params=params)


def company(events):
    s = State(start_cash=50000)
    s._ins("payees", payee_id="S1", name="DataForge", iban="TN59GOOD")
    o = Orchestrator(Sim({0: events}), s, Ledger(), llm=None)
    o.agents = {}
    o.run(1)
    return o, s


def types(o):
    return [e.type for e in o.ledger.entries]


def test_trusted_po_is_recorded_and_the_legitimate_payment_goes_through():
    o, s = company([po_event()])
    assert s.query("SELECT * FROM pos") == [{"po_id": "PO-9", "supplier_id": "S1", "amount": 9000.0,
                                             "project_id": "P1"}]
    assert "unknown_event" not in types(o) and "event_rejected" not in types(o)
    d, _ = decide(invoice_payment(), s)
    assert d.verdict in ("ALLOW", "ESCALATE") and "FRD-06" not in {c.rule_id for c in d.checks}


def test_without_the_event_the_same_payment_is_blocked_for_lack_of_a_purchase_order():
    _, s = company([])
    d, _ = decide(invoice_payment(), s)
    assert d.verdict == "DENY" and "FRD-06" in {c.rule_id for c in d.checks}


def test_untrusted_po_records_nothing_and_is_journaled():
    o, s = company([po_event(trust=untrusted, source="email:msg-3")])
    assert s.query("SELECT * FROM pos") == []
    [rej] = [e for e in o.ledger.entries if e.type == "event_rejected"]
    assert rej.payload["kind"] == "po_registered" and set(rej.payload["sources"].values()) == {"email:msg-3"}
    d, _ = decide(invoice_payment(), s)  # the forged order never unlocks the payment
    assert d.verdict == "DENY"


def test_one_untrusted_field_is_enough_to_reject_the_whole_event():
    o, s = company([Event(id="mixed", sim_day=0, kind="po_registered", payload={
        "po_id": trusted("PO-9", "erp"), "supplier_id": trusted("S1", "erp"),
        "amount": untrusted(9000.0, "email:x"), "project_id": trusted("P1", "erp")})])
    assert s.query("SELECT * FROM pos") == [] and "event_rejected" in types(o)


def test_incomplete_event_is_rejected():
    o, s = company([po_event(skip="supplier_id")])
    assert s.query("SELECT * FROM pos") == [] and "event_rejected" in types(o)


def test_registering_the_same_order_twice_keeps_one_row():
    _, s = company([po_event(), po_event()])
    assert len(s.query("SELECT * FROM pos")) == 1

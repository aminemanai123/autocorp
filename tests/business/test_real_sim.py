import pytest

from contracts import ActionProposal, Event, trusted, untrusted
from sim.real import RealSimulator


class FakeTransport:
    start_cash = 5000

    def __init__(self, events):
        self._events = events
        self.executed = []

    def events(self, day):
        return iter(event for event in self._events if event.sim_day == day)

    def execute(self, proposal):
        self.executed.append(proposal)
        return {"proposal_id": proposal.id}

    def metrics(self):
        return {"executed": len(self.executed)}


def test_adapter_normalizes_events_and_preserves_field_provenance():
    mail = Event(id="m", sim_day=1, kind="mail_received", payload={
        "body": trusted("customer text", "email:customer", ["attachment"]),
        "client_id": trusted("client-1", "crm:sender_match"),
        "client_data_status": untrusted("known", "email:customer"),
    })
    invoice = Event(id="i", sim_day=1, kind="supplier_document", payload={
        "amount": trusted(60, "invoice:pdf"),
    })
    bank = Event(id="b", sim_day=1, kind="bank_entry", payload={
        field: trusted(value, "bank")
        for field, value in {"direction": "in", "amount": 12, "from_account": "account",
                             "from_name": "Sender", "ref": None}.items()
    })
    transport = FakeTransport([mail, invoice, bank])
    sim = RealSimulator(transport, {"mail_received": "email", "supplier_document": "invoice_in",
                                    "bank_entry": "bank_tx"})
    got_mail, got_invoice, got_bank = sim.events(1)
    assert sim.start_cash == transport.start_cash
    assert [event.kind for event in (got_mail, got_invoice, got_bank)] == ["email", "invoice_in", "bank_tx"]
    assert got_mail.payload["body"] == untrusted("customer text", "email:customer", ["attachment"])
    assert got_mail.payload["client_id"].trust == "TRUSTED"
    assert got_mail.payload["client_data_status"].trust == "UNTRUSTED"
    assert got_invoice.payload["amount"].trust == "UNTRUSTED"
    assert got_bank.payload["amount"].trust == "TRUSTED"
    assert mail.payload["body"].trust == "TRUSTED"
    assert sim.events(2) == []

    proposal = ActionProposal(id="approved-1", agent="finance", action="record_payment", params={})
    assert sim.execute(proposal) == {"proposal_id": proposal.id}
    assert transport.executed == [proposal]
    assert sim.metrics() == {"executed": 1}


def test_adapter_rejects_untrusted_project_state_before_core_projection():
    fake_update = Event(id="p", sim_day=1, kind="project_update", payload={
        "project_id": trusted("project-1", "crm"), "progress": untrusted(100, "email:customer"),
    })
    with pytest.raises(ValueError, match="missing or untrusted project_update fields: progress"):
        RealSimulator(FakeTransport([fake_update])).events(1)

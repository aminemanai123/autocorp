import pytest

from agents.business.common import EmailTriage
from agents.business.delivery import Delivery
from agents.business.finance import Finance
from agents.business.growth import Growth
from agents.business.messages import render_message
from contracts import ActionProposal, Event, trusted, untrusted
from core.llm import FakeLLM
from core.state import State
from tests.business.test_agents import email


def test_growth_offers_audit_until_crm_verifies_data():
    state = State()
    state.sim_day = 2
    event = email("Nous souhaitons un tableau de bord en 3 jours.")
    event.payload["client_data_status"] = untrusted("known", "email:customer")

    growth = Growth()
    audit, = growth.handle([event], state, FakeLLM())
    assert audit.params["package"].value == "audit"
    assert audit.params["price"].value == state.policy("sales.catalog.audit.price")
    assert "audit payant" in audit.params["body"].value
    state.apply_execution(audit, {"quote_id": "audit-quote"}, "growth")

    assert growth.handle([event], state, FakeLLM()) == []
    event.payload["client_data_status"] = trusted("known", "crm:feasibility")
    event.payload["body"] = untrusted("Nous souhaitons un tableau de bord.", "email:customer")
    quote, = growth.handle([event], state, FakeLLM())
    assert quote.params["package"].value == "dashboard"


def test_quote_copy_uses_policy_options_and_constrained_personalization():
    class SalesLLM(FakeLLM):
        def structured(self, schema, system, user, tier="small"):
            return EmailTriage(category="lead", package="dashboard", personalization="planning")

    state = State()
    state.sim_day = 2
    quote, = Growth().handle([email("Pouvez-vous chiffrer un tableau de bord ?")], state, SalesLLM())
    body = quote.params["body"].value
    assert "Merci pour les précisions apportées sur votre calendrier." in body
    assert [line.split()[1] for line in body.splitlines() if line.startswith("- ")] == [
        "Standard", "Urgent", "Express",
    ]
    assert "7500.00" in body
    assert quote.params["body"].trust == "UNTRUSTED"

    decline, = Growth().handle([email("Nous souhaitons un tableau de bord en 2 jours.")], state, FakeLLM())
    assert decline.action == "send_email"
    assert "un autre calendrier" in decline.params["body"].value
    assert "42.50" in render_message("amendment", project_ref="p", scope="Second report", price=42.5, delivery_days=3)
    assert "jour 8" in render_message("delay", project_ref="p", promised_day=6, projected_day=8)


def test_delivery_reserves_only_from_a_trusted_prequote_request():
    state = State()
    state.sim_day = 2
    payload = {
        field: trusted(value, "ledger:commitment_request")
        for field, value in {
            "request_id": "req-1", "project_id": "draft-1", "package": "dashboard",
            "start_day": 3, "delivery_day": 16,
        }.items()
    }
    request = Event(id="event-request", kind="capacity_requested", sim_day=2, payload=payload)
    spoof = request.model_copy(update={"payload": {**payload, "delivery_day": untrusted(4, "email:customer")}})
    assert Delivery().handle([spoof], state, FakeLLM()) == []
    reservation, = Delivery().handle([request], state, FakeLLM())
    assert reservation.action == "reserve_capacity"
    assert reservation.params["effort_pd"].value == state.policy("sales.catalog.dashboard.effort_pd")
    assert reservation.params["delivery_day"].source == "ledger:commitment_request"
    assert reservation.idempotency_key == "capacity:req-1"
    state.apply_execution(reservation, {"capacity_ref": "confirmed-slot"}, "delivery")
    assert Delivery().handle([request], state, FakeLLM()) == []


@pytest.mark.parametrize(("kind", "due_day"), [("deposit", 2), ("balance", 17)])
def test_finance_reminds_after_three_days_while_invoice_has_a_balance(kind, due_day):
    state = State()
    state.sim_day = 2
    invoice_id = "invoice-1"
    invoice = ActionProposal(
        id="issue-1", agent="finance", action="issue_invoice",
        params={key: trusted(value, "ledger:quote") for key, value in
                {"client_id": "client-1", "amount": 100, "vat": 19, "kind": kind}.items()},
    )
    state.apply_execution(invoice, {"invoice_id": invoice_id}, "finance")
    state.sim_day = due_day + 2
    assert Finance().handle([], state, FakeLLM()) == []

    def receive(tx_id, amount):
        fields = {"direction": "in", "from_account": "account-1", "from_name": "Client",
                  "amount": amount, "ref": invoice_id}
        state.apply_event(Event(id=tx_id, sim_day=state.sim_day, kind="bank_tx",
                                payload={key: trusted(value, "bank") for key, value in fields.items()}))

    state.sim_day = due_day + 3
    receive("tx-1", 60)
    receive("tx-1", 60)
    reminder, = Finance().handle([], state, FakeLLM())
    assert reminder.action == "send_email"
    assert reminder.params["due_day"].value == due_day
    assert reminder.params["outstanding"].value == 59
    assert "59.00" in reminder.params["body"].value
    assert reminder.idempotency_key == "reminder:invoice-1"
    receive("tx-2", 59)
    assert Finance().handle([], state, FakeLLM()) == []


def test_finance_does_not_repeat_a_sent_reminder():
    state = State()
    state.db.execute("INSERT INTO invoices_out VALUES ('invoice-1', 'client-1', 100, 0, 'deposit', 0)")
    state.sim_day = 3
    reminder, = Finance().handle([], state, FakeLLM())
    state.apply_execution(reminder, {"sent": True}, "finance")
    state.sim_day = 4
    assert Finance().handle([], state, FakeLLM()) == []

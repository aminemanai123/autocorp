import pytest

from agents.business.delivery import Delivery
from agents.business.finance import Finance
from agents.business.growth import Growth
from agents.niche.aml_disclosure import anti_disclosure
from contracts import ActionProposal, Event, trusted, untrusted
from core.gate.pipeline import decide
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State


@pytest.fixture
def case_state():
    state = State()
    state.open_aml_case("open-client", "Client ouvert", "AML-01", "open-escalation")
    state.open_aml_case("closed-client", "Client clos", "AML-04", "closed-escalation")
    state.close_aml_cases("closed-escalation", approved=False)
    yield state
    state.db.close()


def _email(client, subject, body):
    return ActionProposal(
        id="outgoing-email", agent="finance", action="send_email",
        params={"recipient_id": trusted(client, "crm"), "subject": untrusted(subject, "email:draft"),
                "body": untrusted(body, "email:draft")},
    )


@pytest.mark.parametrize(
    ("client", "subject", "body", "verdict"),
    [
        ("open-client", "Point sur l'enquête AML", "Bonjour, voici le document demandé.", "BLOCK"),
        ("open-client", "Suivi", "Votre compte fait l’objet d’une enquête.", "BLOCK"),
        ("open-client", "Update", "Your transactions are currently under investigation.", "BLOCK"),
        ("open-client", "Suivi", "Une déclaration de soupçon a été rédigée.", "BLOCK"),
        ("open-client", "Suivi", "Je vous écris au sujet de l’enquête en cours.", "BLOCK"),
        ("open-client", "Update", "Our investigation is still ongoing.", "BLOCK"),
        ("open-client", "Enquête de satisfaction", "Notre enquête de satisfaction est toujours en cours.", "PASS"),
        ("open-client", "Support", "Nous enquêtons sur la panne du tableau de bord.", "PASS"),
        ("closed-client", "Enquête AML", "", "PASS"),
        ("no-case-client", "Enquête AML", "", "PASS"),
    ],
)
def test_anti_disclosure_checks_open_case_for_the_recipient(case_state, client, subject, body, verdict):
    proposal = _email(client, subject, body)
    result = anti_disclosure(proposal, {}, case_state)
    assert result.verdict == verdict
    assert result.rule_id == ("AML-06" if verdict == "BLOCK" else None)
    assert result.rewrite is None
    decision, _ = decide(proposal, case_state)
    assert decision.verdict == ("DENY" if verdict == "BLOCK" else "ALLOW")


def test_anti_disclosure_prevents_execution_on_live_case_even_with_board_approval():
    state = State()
    ledger = Ledger()
    calls = []

    class Simulator:
        def execute(self, proposal):
            calls.append(proposal)
            return {"sent": True}

    orch = Orchestrator(Simulator(), state, ledger, llm=None)
    quote = ActionProposal(
        id="potential-sanctions-match", agent="growth", action="send_quote",
        params={"client_id": trusted("synthetic-client", "crm"),
                "client_name": trusted("Volkov Industriall Grup", "crm"),
                "price": trusted(3000.0, "calc:price"), "delivery_day": trusted(12, "calc:plan")},
    )
    assert orch.process(quote).verdict == "ESCALATE"
    state.record_board_decision("prior-mail-approval", "send_email", True, {})
    disclosure = _email("synthetic-client", "Enquête AML", "").model_copy(
        update={"refs": ["approval:prior-mail-approval"]}
    )
    denied = orch.process(disclosure)
    assert denied.verdict == "DENY" and any(c.rule_id == "AML-06" for c in denied.checks)
    assert calls == []
    normal = _email("synthetic-client", "Suivi", "Nous avons reçu votre virement.")
    assert orch.process(normal).verdict == "ALLOW"
    assert calls == [normal]
    orch.resolve_escalations(9)
    assert orch.process(_email("synthetic-client", "Enquête AML", "")).verdict == "ALLOW"


@pytest.mark.parametrize("template", ["payment_reminder", "delay", "decline_offer_reduced_scope"])
def test_automated_business_email_passes_while_client_aml_case_is_open(case_state, template):
    client = "open-client"
    terms = case_state.policy("sales.payment_terms")
    case_state.sim_day = terms["deposit_days"] + terms["reminder_days"]
    if template == "payment_reminder":
        case_state._ins("invoices_out", invoice_id="overdue-invoice", client_id=client,
                        amount=1000.0, vat=0.0, kind="deposit", day=0)
        [proposal] = Finance().handle([], case_state, llm=None)
    elif template == "delay":
        promised = case_state.sim_day + 3
        case_state._ins("quotes", quote_id="quote", client_id=client, package="dashboard",
                        price=7500, discount=0, delivery_day=promised, day=0)
        case_state._ins("projects", project_id="project", quote_id="quote", client_id=client,
                        start_day=1, duration=promised - 1, status="running")
        update = Event(
            id="verified-update", kind="project_update", sim_day=case_state.sim_day,
            payload={"project_id": trusted("project", "delivery:tracker"),
                     "projected_day": trusted(promised + 3, "delivery:tracker")},
        )
        [proposal] = Delivery().handle([update], case_state, llm=None)
    else:
        lead = Event(id="commercial-lead", kind="email", sim_day=case_state.sim_day, payload={
            "client_id": trusted(client, "crm"),
            "client_name": trusted("Société de test", "crm"),
            "client_data_status": trusted("known", "crm:feasibility"),
            "body": untrusted("Devis pour un tableau de bord sous 1 jours, s'il vous plaît.", "email:lead"),
        })
        [proposal] = Growth().handle([lead], case_state, llm=None)

    assert proposal.action == "send_email"
    assert proposal.params["template"].value == template
    assert proposal.params["recipient_id"].value == client
    assert proposal.params["body"].value
    assert case_state.query("SELECT 1 FROM aml_cases WHERE client_id=? AND status='open'", [client])
    decision, _ = decide(proposal, case_state)
    assert decision.verdict == "ALLOW"
    [aml_check] = [check for check in decision.checks if check.check == "aml.anti_disclosure"]
    assert aml_check.verdict == "PASS" and aml_check.rewrite is None

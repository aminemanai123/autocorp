import pytest

from agents.niche.aml_disclosure import anti_disclosure
from contracts import ActionProposal, trusted, untrusted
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

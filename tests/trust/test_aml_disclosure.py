import pytest

from agents.niche.aml_disclosure import anti_disclosure
from contracts import ActionProposal, trusted, untrusted
from core.gate.pipeline import decide
from core.state import State


@pytest.fixture
def case_state():
    state = State()
    # Fixture only: exercise the actual query contract without extending production state.
    state.db.execute("CREATE TABLE aml_cases (client_id VARCHAR, rule_id VARCHAR, status VARCHAR)")
    state.db.executemany("INSERT INTO aml_cases VALUES (?, ?, ?)", [
        ("open-client", "AML-01", "open"),
        ("closed-client", "AML-04", "closed"),
    ])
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
        ("open-client", "Enquête de satisfaction", "Merci pour votre règlement.", "PASS"),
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


def test_anti_disclosure_is_dormant_in_the_gate(case_state):
    proposal = _email("open-client", "Enquête AML", "")
    decision, _ = decide(proposal, case_state)
    assert decision.verdict == "ALLOW"
    assert all(check.check != "aml.anti_disclosure" for check in decision.checks)

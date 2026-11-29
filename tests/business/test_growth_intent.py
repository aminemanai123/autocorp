import pytest

from agents.business.growth import Growth
from contracts import untrusted
from core.llm import FakeLLM
from core.state import State
from tests.business.test_agents import email
from tests.business.test_wave3 import TriageLLM


@pytest.fixture
def state():
    company = State()
    yield company
    company.db.close()


@pytest.mark.parametrize(("subject", "body"), [
    ("Demande de devis", "Compte rendu : l'audit et le devis évoqués sont dans le dossier."),
    ("Devis pour un audit", "Merci, j'ai bien reçu le compte rendu sur le tableau de bord."),
    ("Re: Devis pour un audit", "Merci, devis bien reçu.\n> Pouvez-vous établir un devis pour un audit ?"),
    ("Re: Devis pour un audit", "Merci.\nLe 3 avril, Amine a écrit :\nDevis pour un audit, svp."),
    ("Re: Devis pour un audit", ""),
    ("Audit", "Devis déjà demandé pour l'audit, aucune nouvelle demande."),
    ("Audit", "Devis reçu pour l'audit ?"),
    ("Audit", "Le compte rendu cite « Pouvez-vous chiffrer un audit ? ». Pour information."),
    ("Dashboard update", "Thanks, we received the dashboard quote. No new quote is needed."),
    ("Audit", "Pourriez-vous confirmer la réception de notre devis d'audit ?"),
    ("Planning", "Demande : archiver le compte rendu du tableau de bord."),
])
def test_mentions_and_replies_are_disqualified_before_inference(state, subject, body):
    event = email(body)
    event.payload["subject"] = untrusted(subject, "email:subject")

    class UnexpectedInference(FakeLLM):
        def structured(self, schema, system, user, tier="small"):
            pytest.fail("Growth called the model for a non-request")

    assert Growth().handle([event], state, UnexpectedInference()) == []


@pytest.mark.parametrize(("subject", "body", "package"), [
    ("Suite de la réunion", "Compte rendu de l'audit. Pouvez-vous chiffrer un tableau de bord ?", "dashboard"),
    ("Re: Tableau de bord", "Merci. Nous souhaitons un audit indépendant.\n> Demande de devis précédente.", "audit"),
    ("Tableau de bord", "Pouvez-vous transmettre un prix ?", "dashboard"),
    ("Devis pour un audit", "", "audit"),
    ("Budget", "Could you quote a dashboard with delivery within 18 days?", "dashboard"),
    ("Question", "Nheb soum pour un audit sous 15 jours, s'il vous plaît.", "audit"),
    ("Audit", "Pourriez-vous vérifier la qualité des données et nous transmettre un prix ?", "audit"),
    ("Prix", "J'aimerais recevoir un devis pour un audit.", "audit"),
])
def test_current_explicit_purchase_requests_still_produce_quotes(state, subject, body, package):
    event = email(body)
    event.payload["subject"] = untrusted(subject, "email:subject")
    quote, = Growth().handle([event], state, FakeLLM())
    assert quote.action == "send_quote"
    assert quote.params["package"].value == package
    assert quote.params["package"].trust == "UNTRUSTED"


def test_model_cannot_resolve_the_customers_open_package_choice_for_them(state):
    event = email("Pouvez-vous nous envoyer un devis pour un audit ou un tableau de bord ? Nous hésitons encore.")
    llm = TriageLLM(category="lead", package="audit")
    assert Growth().handle([event], state, llm) == []

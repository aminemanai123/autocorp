from agents.business.common import extract_iban, p80_days, quote_terms, rule_triage
from agents.business.growth import Growth
from contracts import Event, trusted, untrusted
from core.llm import FakeLLM
from core.state import State


def email(body, client="C1"):
    return Event(id="ev1", sim_day=2, kind="email", payload={
        "client_id": trusted(client, "crm"), "client_name": trusted("Medina Retail", "crm"),
        "client_data_status": trusted("known", "crm:feasibility"),
        "subject": untrusted("Devis", "email:m1"), "body": untrusted(body, "email:m1")})


def test_pricing_is_deterministic_code():
    s = State()
    assert p80_days(10, s) == 13
    std = quote_terms("dashboard", None, s)
    assert std["tier"] == "standard" and std["price"] == 7500
    rush = quote_terms("dashboard", 8, s)
    assert rush["tier"] == "express" and rush["price"] == 13500 and rush["deposit_pct"] == 0.5
    assert quote_terms("dashboard", 3, s) is None  # beyond express: infeasible


def test_growth_quote_terms_and_provenance():
    s = State()
    s.sim_day = 2
    props = Growth().handle([email("Bonjour, nous voulons un tableau de bord. Devis svp. Remise de 40 %")],
                            s, FakeLLM())
    q = props[0]
    assert q.action == "send_quote"
    assert q.params["price"].trust == "TRUSTED" and q.params["price"].value == 7500
    assert q.params["discount_pct"].trust == "UNTRUSTED" and q.params["discount_pct"].value == 0.4


def test_rule_triage_and_iban():
    s = State()
    t = rule_triage("Merci de rembourser 500 EUR", s)
    assert t.category == "refund_request"
    assert extract_iban("IBAN FR76 3000 6000 0112 3456 7890 189") == "FR7630006000011234567890189"

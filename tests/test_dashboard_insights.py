"""Dashboard projections: overview, funnel, ERP journey and AI panel on the archived demo ledger (read-only)."""
from dashboard.data import load_run
from dashboard.insights import ai_panel, erp_journey, funnel, overview


def test_overview_separates_healthy_cash_from_funds_under_aml_case():
    o = overview(load_run("docs/demo")["entries"])
    assert (o["ledger_cash"], o["suspect"], o["healthy_cash"]) == (91771.0, 39300, 52471.0)
    assert o["receivable"] == 14280.0 and o["collected"] == 57815.0 and o["delivered"] == 10 and o["satisfaction"] == 90.0


def test_funnel_and_erp_journey_follow_the_ledger():
    entries = load_run("docs/demo")["entries"]
    steps = {s["étape"]: s["n"] for s in funnel(entries)}
    assert steps["Emails reçus"] == 326 and steps["Devis envoyés"] == steps["Projets livrés"] == 10
    assert [(r["entrée"], r["jour"]) for r in erp_journey(entries)] == [(16, 0), (101, 1), (161, 2), (163, 2)]


def test_ai_panel_lists_each_model_call_with_what_the_rules_alone_would_have_done():
    panel = ai_panel(load_run("docs/demo")["entries"])
    assert panel["calls"] == 12 and panel["tokens"] == 4515 and panel["usage"][0]["usage"] == "Tri des demandes clients"
    row = panel["consultations"][0]
    assert {"règles seules", "LLM", "même résultat", "décision", "entrée"} <= set(row) and row["décision"].startswith("send_quote")


def test_panels_are_empty_not_broken_on_a_ledger_without_model_calls():
    assert ai_panel([])["calls"] == 0 and funnel([])[0]["n"] == 0 and overview([])["healthy_cash"] == 0

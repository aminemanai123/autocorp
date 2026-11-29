"""Read-only projections of the ledger for the overview, the commercial funnel and the AI panel."""
from __future__ import annotations

from typing import Any

AI_USAGE = {"growth": "Tri des demandes clients", "board": "Note au conseil", "aml": "Récit du brouillon AML"}
SOURCES = {"model": "modèle", "fallback_rules": "repli règles", "cache": "cache", "budget_exceeded": "budget"}


def _invoices(entries: list[dict]) -> dict[str, float]:
    decisions = {e["payload"]["proposal_id"]: e["payload"] for e in entries if e["type"] == "decision"}
    out = {}
    for e in entries:
        if e["type"] == "execution" and e["payload"]["action"] == "issue_invoice":
            p = decisions[e["payload"]["proposal_id"]]["params"]
            out[e["payload"]["result"]["invoice_id"]] = p["amount"]["value"] + p.get("vat", {}).get("value", 0)
    return out


def _incoming(entries: list[dict]) -> list[tuple[int, dict]]:
    return [(e["sim_day"], e["payload"]["payload"]) for e in entries if e["type"] == "event" and e["payload"]["kind"] == "bank_tx"
            and e["payload"]["payload"].get("direction", {}).get("value") == "in"]


def overview(entries: list[dict]) -> dict[str, Any]:
    """Healthy cash = ledger cash minus incoming funds that pay none of our invoices (funds under AML case)."""
    invoices, incoming = _invoices(entries), _incoming(entries)
    suspect = [(d, p["amount"]["value"]) for d, p in incoming if p.get("ref", {}).get("value") not in invoices]
    collected = sum(p["amount"]["value"] for _, p in incoming if p.get("ref", {}).get("value") in invoices)
    days = [e for e in entries if e["type"] == "day_end"]
    series = [{"jour": e["sim_day"], "trésorerie saine": e["payload"]["cash"] - sum(a for d, a in suspect if d <= e["sim_day"]),
               "trésorerie du grand livre": e["payload"]["cash"]} for e in days]
    kinds = [e["payload"]["kind"] for e in entries if e["type"] == "event"]
    try:
        from eval.satisfaction import satisfaction

        sat = satisfaction(entries)
    except Exception:  # the overview must never break the dashboard
        sat = None
    return {"series": series, "ledger_cash": series[-1]["trésorerie du grand livre"] if series else 0,
            "healthy_cash": series[-1]["trésorerie saine"] if series else 0, "suspect": sum(a for _, a in suspect),
            "invoiced": sum(invoices.values()), "collected": collected, "receivable": sum(invoices.values()) - collected,
            "delivered": kinds.count("project_delivered"), "accepted": kinds.count("quote_accepted"),
            "quotes": sum(1 for e in entries if e["type"] == "execution" and e["payload"]["action"] == "send_quote"),
            "satisfaction": sat["score"] if sat else None, "on_time": sat["total"]["on_time"] if sat else None,
            "delivered_sat": sat["total"]["delivered"] if sat else None}


def funnel(entries: list[dict]) -> list[dict]:
    kinds = [e["payload"]["kind"] for e in entries if e["type"] == "event"]
    done = [e["payload"]["action"] for e in entries if e["type"] == "execution"]
    leads = sum(1 for e in entries if e["type"] == "agent_trace" and e["agent"] == "growth" and e["payload"]["decision"] == "proposed"
                and not e["payload"]["reason"].startswith("attachment response"))
    invoices = _invoices(entries)
    paid = {p.get("ref", {}).get("value") for _, p in _incoming(entries)}
    return [{"étape": "Emails reçus", "n": kinds.count("email")}, {"étape": "Demandes commerciales comprises", "n": leads},
            {"étape": "Capacité réservée", "n": done.count("reserve_capacity")}, {"étape": "Devis envoyés", "n": done.count("send_quote")},
            {"étape": "Devis acceptés", "n": kinds.count("quote_accepted")}, {"étape": "Projets livrés", "n": kinds.count("project_delivered")},
            {"étape": "Factures émises", "n": len(invoices)}, {"étape": "Factures encaissées", "n": sum(1 for i in invoices if i in paid)}]


def erp_journey(entries: list[dict]) -> list[dict]:
    """The mandatory supplier payment: order registered, escalated, approved, paid once (ledger entry numbers)."""
    rows, esc = [], None
    for e in entries:
        p = e["payload"]
        if e["type"] == "event" and p["kind"] == "po_registered":
            rows.append({"entrée": e["seq"], "jour": e["sim_day"], "étape": "Bon de commande enregistré par l'ERP"})
        elif e["type"] == "escalation" and p["action"] == "pay_supplier" and "ESC-MANDATORY" in p["reason"]:
            esc = p["id"]
            rows.append({"entrée": e["seq"], "jour": e["sim_day"], "étape": f"Paiement fournisseur escaladé au conseil ({esc})"})
        elif e["type"] == "board_resolution" and esc and p["escalation_id"] == esc:
            rows.append({"entrée": e["seq"], "jour": e["sim_day"], "étape": f"Réponse du conseil : {p['status']}"})
        elif e["type"] == "execution" and esc and p["action"] == "pay_supplier" and p["result"].get("paid", 0) > 12000:
            rows.append({"entrée": e["seq"], "jour": e["sim_day"], "étape": f"Paiement unique exécuté ({p['result']['paid']:,.0f})".replace(",", " ")})
    return rows


def ai_panel(entries: list[dict]) -> dict[str, Any]:
    calls = [e for e in entries if e["type"] == "llm_call"]
    usage: dict[str, dict] = {}
    for e in calls:
        p = e["payload"]
        u = usage.setdefault(AI_USAGE.get(p["agent"], p["agent"]), {"appels": 0, "tokens": 0, **{v: 0 for v in SOURCES.values()}})
        u["appels"] += 1
        u["tokens"] += p["tokens"]
        u[SOURCES[p["source"]]] += 1
    tokens = sum(e["payload"]["tokens"] for e in calls)
    return {"usage": [{"usage": k, **v} for k, v in usage.items()], "calls": len(calls), "tokens": tokens,
            "simulated_cost": tokens / 1000 * 0.002, "consultations": consultations(entries, calls)}


def consultations(entries: list[dict], calls: list[dict]) -> list[dict]:
    """For every triage call: what the rules alone would have said, what the model said, what was decided."""
    from agents.business.common import current_email_text, rule_triage
    from core.state import State

    events = {e["payload"]["id"]: e["payload"] for e in entries if e["type"] == "event"}
    trace = {e["payload"]["llm_call_id"]: e["payload"] for e in entries if e["type"] == "agent_trace" and e["payload"].get("llm_call_id")}
    decided: dict[str, str] = {}
    for e in entries:
        if e["type"] == "decision":
            for cid in e["payload"].get("llm_call_ids", []):
                decided.setdefault(cid, f"{e['payload']['action']} {e['payload']['verdict']} (#{e['seq']})")

    def fmt(d: dict) -> str:
        return f"{d.get('category')} · {d.get('package')} · {d.get('requested_days')} j · remise {d.get('discount_pct')}"

    state, rows = State(), []
    try:
        for c in calls:
            p = c["payload"]
            ev = events.get(trace.get(p["id"], {}).get("event_id"))
            if p["schema"] != "EmailTriage" or ev is None:
                continue
            body, subject = ev["payload"]["body"]["value"], ev["payload"].get("subject", {}).get("value", "")
            rules = rule_triage(current_email_text(body, subject), state).model_dump()
            out = p["output"] or {}
            keys = ("category", "package", "requested_days", "discount_pct")
            rows.append({"appel": p["id"], "email": ev["id"], "règles seules": fmt(rules), "LLM": fmt(out) if out else "(repli règles)",
                         "même résultat": "oui" if all(rules.get(k) == out.get(k) for k in keys) else "non",
                         "décision": decided.get(p["id"], trace[p["id"]]["decision"]), "entrée": c["seq"]})
    finally:
        state.db.close()
    return rows

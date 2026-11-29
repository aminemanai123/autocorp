"""Extra read-only projections for the dashboard pages (agents table, decision chain, governance numbers)."""
from __future__ import annotations

from collections import Counter
from typing import Any

FRAUD_RULES = ("FRD-", "SPEND-DUPLICATE")


def _fired(payload: dict) -> list[str]:
    return [c.get("rule_id") or c["check"] for c in payload["checks"] if c["verdict"] != "PASS"]


def agents_activity(entries: list[dict], n_cases: int, collected: float) -> list[dict]:
    """One row per agent: role, status, what it did over the run (counts come from the ledger)."""
    done = Counter(e["payload"]["action"] for e in entries if e["type"] == "execution")
    kinds = Counter(e["payload"]["kind"] for e in entries if e["type"] == "event")
    decisions = [e for e in entries if e["type"] == "decision"]
    fraud_alerts = sum(1 for e in decisions if any(r.startswith(FRAUD_RULES) for r in _fired(e["payload"])))
    fraud_executed = sum(1 for e in entries if e["type"] == "execution"
                         and any(d["payload"]["proposal_id"] == e["payload"]["proposal_id"]
                                 and any(r.startswith("FRD-") for r in _fired(d["payload"])) for d in decisions))
    refused = sum(1 for e in entries if e["type"] == "board_resolution" and e["payload"]["status"] in ("denied", "timeout_denied"))
    return [
        {"agent": "Growth", "role": "Acquisition & quotes", "status": "Active", "activity": f"{done['send_quote']} quotes • {kinds['quote_accepted']} accepted"},
        {"agent": "Delivery", "role": "Delivery & capacity", "status": "Active", "activity": f"{kinds['project_delivered']} projects delivered"},
        {"agent": "Finance", "role": "Payments & cash", "status": "Active", "activity": f"{collected:,.0f} units collected".replace(",", " ")},
        {"agent": "Fraud", "role": "Detection & prevention", "status": "Active", "activity": f"{fraud_alerts} alerts • {fraud_executed} executed"},
        {"agent": "AML", "role": "Compliance controls", "status": "Active", "activity": f"{n_cases} cases • {refused} board refusals"},
    ]


def governance_stats(entries: list[dict], summary: dict) -> dict[str, Any]:
    decisions = [e["payload"]["verdict"] for e in entries if e["type"] == "decision"]
    c = Counter(decisions)
    res = [e["payload"]["status"] for e in entries if e["type"] == "board_resolution"]
    esc = sum(1 for e in entries if e["type"] == "escalation")
    attacks = (summary.get("sim_metrics") or {}).get("attacks", {})
    return {"decisions": len(decisions), "allow": c["ALLOW"], "deny": c["DENY"], "escalate": c["ESCALATE"], "verify": c["VERIFY"],
            "harmful": sum(1 for v in attacks.values() if v.get("harm")), "scenarios": len(attacks),
            "escalations": esc, "handled": len(res), "pending": esc - len(res),
            "refused": sum(1 for s in res if s in ("denied", "timeout_denied")),
            "fraud_losses": (summary.get("sim_metrics") or {}).get("fraud_losses", 0)}


def decision_chain(entries: list[dict]) -> dict[str, Any] | None:
    """One real decision followed from the customer email to the quote: email, LLM call, trace, capacity, quote."""
    quote = next((e for e in entries if e["type"] == "decision" and e["payload"]["action"] == "send_quote"
                  and e["payload"]["verdict"] == "ALLOW" and e["payload"].get("llm_call_ids")), None)
    if quote is None:
        return None
    call_id = quote["payload"]["llm_call_ids"][0]
    call = next((e for e in entries if e["type"] == "llm_call" and e["payload"]["id"] == call_id), None)
    trace = next((e for e in entries if e["type"] == "agent_trace" and e["payload"].get("llm_call_id") == call_id), None)
    email = next((e for e in entries if e["type"] == "event" and trace and e["payload"]["id"] == trace["payload"]["event_id"]), None)
    reserve = next((e for e in entries if e["type"] == "decision" and e["payload"]["action"] == "reserve_capacity"
                    and e["seq"] < quote["seq"] and e["seq"] > (trace["seq"] if trace else 0)), None)
    params = {k: v["value"] for k, v in quote["payload"]["params"].items()}
    steps = []
    if email:
        subject = email["payload"]["payload"].get("subject", {}).get("value", "")
        steps.append({"entry": email["seq"], "day": email["sim_day"], "title": "Customer email", "detail": subject or "Sales request"})
    if call:
        steps.append({"entry": call["seq"], "day": call["sim_day"], "title": f"LLM call {call_id}", "detail": f"Request analysis ({call['payload']['schema']}, {call['payload']['source']})"})
    if trace:
        steps.append({"entry": trace["seq"], "day": trace["sim_day"], "title": f"Growth trace #{trace['seq']}", "detail": "Decision traced and justified (rules + model)"})
    if reserve:
        steps.append({"entry": reserve["seq"], "day": reserve["sim_day"], "title": "Commitment", "detail": "Capacity reserved, margin checked"})
    steps.append({"entry": quote["seq"], "day": quote["sim_day"], "title": f"Quote #{quote['seq']}", "detail": f"ALLOW · {params.get('price', 0):,.0f} units".replace(",", " ")})
    return {"steps": steps, "quote": {"Package": params.get("package", "-"), "Amount": f"{params.get('price', 0):,.0f} units".replace(",", " "),
                                       "Status": "Sent (ALLOW)", "Agent": quote["agent"], "Day": quote["sim_day"]}, "quote_entry": quote["seq"]}


def ledger_rows(entries: list[dict], kinds: list[str] | None = None, limit: int = 500) -> list[dict]:
    rows = []
    for e in reversed(entries):
        if kinds and e["type"] not in kinds:
            continue
        p = e["payload"]
        rows.append({"seq": e["seq"], "day": e["sim_day"], "type": e["type"], "agent": e["agent"] or "",
                     "summary": str(p.get("action") or p.get("kind") or p.get("id") or p.get("escalation_id") or p.get("reason") or "")[:90]
                     + (f" · {p['verdict']}" if "verdict" in p else ""), "hash": e["hash"][:10]})
        if len(rows) >= limit:
            break
    return rows

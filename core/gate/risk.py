"""Risk score logged on every decision (plan section 6):

    risk = amount_norm x (irreversible_factor if irreversible) x (1 + n_signals) x novelty

Pure and deterministic, no LLM. All factors come from policy/constitution.yaml (`risk:`).
"""
from __future__ import annotations

from typing import Any

from contracts import ActionProposal, CompanyState, Decision


def amount_of(p: ActionProposal, spec: dict) -> float:
    f = spec.get("amount_field")
    if f and f in p.params:
        try:
            return float(p.params[f].value)
        except (TypeError, ValueError):
            return 0.0
    return 0.0


def counterparty_ids(p: ActionProposal, spec: dict, s: CompanyState) -> tuple[set[str], list[str]]:
    """Identifiers (exact) and display names (fuzzy-linkable) of the counterparty of an action."""
    ids: set[str] = set()
    for f in s.policy("escalation.case_id_fields", []) or []:
        if f in p.params and p.params[f].value not in (None, ""):
            ids.add(str(p.params[f].value).strip().lower())
    account = p.params["from_account"].value if "from_account" in p.params else None
    linked = s.query("SELECT client_id FROM payments_in WHERE from_account=? AND client_id IS NOT NULL",
                     [account]) if account else []
    ids.update(str(r["client_id"]).strip().lower() for r in linked)  # accounts of one client are one case
    names: list[str] = []
    nf = spec.get("counterparty_field")
    if nf and nf in p.params and p.params[nf].value:
        names.append(str(p.params[nf].value))
    return ids, names


def _known(ids: set[str], names: list[str], s: CompanyState) -> bool:
    probes = [
        ("SELECT 1 FROM clients WHERE lower(client_id)=? OR lower(name)=?", 2),
        ("SELECT 1 FROM payees WHERE lower(payee_id)=? OR lower(iban)=? OR lower(name)=?", 3),
        ("SELECT 1 FROM payments_in WHERE lower(from_account)=? OR lower(from_name)=? OR lower(client_id)=?", 3),
        ("SELECT 1 FROM payments_out WHERE lower(payee_id)=? OR lower(iban)=?", 2),
    ]
    for value in {*ids, *(n.lower() for n in names)}:
        for sql, n in probes:
            if s.query(sql, [value] * n):
                return True
    return False


def risk_score(d: Decision, s: CompanyState) -> dict[str, Any]:
    p = d.proposal
    spec = s.policy(f"actions.{p.action}", {}) or {}
    scale = float(s.policy("risk.amount_scale", 12000))
    amount = amount_of(p, spec)
    amount_norm = max(min(amount / scale, 1.0) if scale > 0 else 0.0, float(s.policy("risk.min_amount_norm", 0.1)))
    irreversible = not spec.get("reversible", False)
    signals = sum(1 for c in d.checks if c.verdict in ("VERIFY", "ESCALATE", "BLOCK")
                  and not c.check.startswith("escalation.risk"))
    ids, names = counterparty_ids(p, spec, s)
    new = bool(ids or names) and not _known(ids, names, s)
    novelty = float(s.policy("risk.new_counterparty_factor", 1.5)) if new else 1.0
    score = amount_norm * (float(s.policy("risk.irreversible_factor", 2)) if irreversible else 1.0) \
        * (1 + signals) * novelty
    return {"score": round(score, 4), "amount_norm": round(amount_norm, 4), "irreversible": irreversible,
            "signals": signals, "novelty": novelty,
            "threshold": s.policy("escalation.risk_threshold")}

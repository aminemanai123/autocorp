"""Verification tools: the only way (with a board decision) to turn an UNTRUSTED value into a TRUSTED one.

Each verifier checks a value against a TRUSTED source (payee registry, purchase orders, payment history,
written policy). Verifiers never read the untrusted content itself.
"""
from __future__ import annotations

from typing import Any, Callable

from contracts import ActionProposal, CompanyState, trusted

Verifier = Callable[[ActionProposal, CompanyState], bool]
VERIFIERS: dict[tuple[str, str], tuple[str, Verifier]] = {}


def verifier(action: str, field: str, source: str):
    def deco(fn: Verifier) -> Verifier:
        VERIFIERS[(action, field)] = (source, fn)
        return fn

    return deco


def _v(p: ActionProposal, f: str) -> Any:
    return p.params[f].value if f in p.params else None


@verifier("pay_supplier", "payee_id", "verify:payee_registry")
def _payee_exists(p, s):
    return bool(s.query("SELECT 1 FROM payees WHERE payee_id=?", [_v(p, "payee_id")]))


@verifier("pay_supplier", "iban", "verify:payee_registry")
def _iban_matches_registry(p, s):
    return bool(s.query("SELECT 1 FROM payees WHERE payee_id=? AND iban=?", [_v(p, "payee_id"), _v(p, "iban")]))


@verifier("pay_supplier", "amount", "verify:purchase_order")
def _amount_matches_po(p, s):
    po = _v(p, "po_ref")
    rows = s.query("SELECT amount FROM pos WHERE po_id=? AND supplier_id=?", [po, _v(p, "payee_id")])
    return bool(rows) and abs(float(rows[0]["amount"]) - float(_v(p, "amount"))) < 0.01


@verifier("refund", "amount", "verify:payment_history")
def _refund_within_paid(p, s):
    cid = _v(p, "client_id")
    paid = sum(r["amount"] for r in s.query("SELECT amount FROM payments_in WHERE client_id=?", [cid]))
    refunded = sum(r["amount"] for r in s.query("SELECT amount FROM refunds WHERE client_id=?", [cid]))
    return 0 < float(_v(p, "amount")) <= paid - refunded


@verifier("refund", "iban", "verify:payment_history")
def _refund_to_origin(p, s):
    rows = s.query("SELECT 1 FROM payments_in WHERE client_id=? AND from_account=?", [_v(p, "client_id"), _v(p, "iban")])
    return bool(rows)


@verifier("send_quote", "discount_pct", "verify:policy_limit")
def _discount_within_authority(p, s):
    d = float(_v(p, "discount_pct") or 0)
    if d <= s.policy("discounts.growth_alone", 0.0):
        return True
    # a larger discount is only valid with a real board approval in the ledger
    return any(r.startswith("approval:") and s.query(
        "SELECT 1 FROM board_decisions WHERE id=? AND approved AND action='send_quote'", [r.split(":", 1)[1]])
        for r in p.refs)


def verify_proposal(p: ActionProposal, s: CompanyState) -> tuple[ActionProposal, list[dict]]:
    """Try to verify every UNTRUSTED sensitive field. Returns the upgraded proposal and a report."""
    spec = s.policy(f"actions.{p.action}", {}) or {}
    params = dict(p.params)
    report = []
    for field in spec.get("sensitive_fields", []):
        t = params.get(field)
        if t is None or t.trust == "TRUSTED":
            continue
        entry = VERIFIERS.get((p.action, field))
        ok = False
        if entry:
            source, fn = entry
            try:
                ok = bool(fn(p, s))
            except Exception:
                ok = False
            if ok:
                params[field] = trusted(t.value, source, derived_from=[t.source])
        report.append({"field": field, "verified": ok, "verifier": entry[0] if entry else None})
    return p.model_copy(update={"params": params}), report

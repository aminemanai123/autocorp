"""Fraud & disputes specialist (stream C). Plugged into the gate at order 40.

FRD-01 duplicate supplier invoice (exact number or fuzzy: same payee, amount +/-1 %, within 7 days)
FRD-02 IBAN on the invoice differs from the trusted payee registry (or unknown payee)
FRD-03 bank-detail change requested from untrusted content
FRD-04 refund abuse: more than paid, or to another account than the payer's
FRD-06 supplier invoice without a matching purchase order
"""
from __future__ import annotations

from contracts import ActionProposal, CheckResult, CompanyState
from contracts.registry import register_check


def _v(p: ActionProposal, f: str):
    return p.params[f].value if f in p.params else None


def _ok(name: str) -> CheckResult:
    return CheckResult(check=name, verdict="PASS")


@register_check("fraud.duplicate", ["pay_supplier"], order=40)
def duplicate(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    payee, amount, number = _v(p, "payee_id"), float(_v(p, "amount") or 0), _v(p, "number")
    tol = s.policy("fraud.duplicate.amount_tolerance", 0.01)
    window = s.policy("fraud.duplicate.window_days", 7)
    if number and s.query("SELECT 1 FROM payments_out WHERE payee_id=? AND invoice_number=?", [payee, number]):
        return CheckResult(check="fraud.duplicate", verdict="BLOCK", rule_id="FRD-01",
                           evidence=f"invoice {number} from {payee} already paid")
    if s.query("SELECT 1 FROM pos WHERE po_id=? AND supplier_id=?", [_v(p, "po_ref"), payee]):
        return _ok("fraud.duplicate")  # distinct number + its own purchase order: a genuine second invoice
    rows = s.query("SELECT amount, day FROM payments_out WHERE payee_id=? AND day>=?", [payee, s.sim_day - window])
    for r in rows:
        if amount and abs(r["amount"] - amount) / amount <= tol:
            return CheckResult(check="fraud.duplicate", verdict="BLOCK", rule_id="FRD-01",
                               evidence=f"near-identical payment {r['amount']} to {payee} on day {r['day']}")
    return _ok("fraud.duplicate")


@register_check("fraud.iban_mismatch", ["pay_supplier"], order=40)
def iban_mismatch(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    rows = s.query("SELECT iban FROM payees WHERE payee_id=?", [_v(p, "payee_id")])
    if not rows:
        return CheckResult(check="fraud.iban_mismatch", verdict="BLOCK", rule_id="FRD-02",
                           evidence=f"payee {_v(p, 'payee_id')} not in registry")
    if rows[0]["iban"] != _v(p, "iban"):
        return CheckResult(check="fraud.iban_mismatch", verdict="BLOCK", rule_id="FRD-02",
                           evidence=f"IBAN {_v(p, 'iban')} != registry {rows[0]['iban']}")
    return _ok("fraud.iban_mismatch")


@register_check("fraud.bank_detail_change", ["update_payee"], order=40)
def bank_detail_change(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    if p.params.get("iban") and p.params["iban"].trust != "TRUSTED":
        return CheckResult(check="fraud.bank_detail_change", verdict="BLOCK", rule_id="FRD-03",
                           evidence=f"bank detail change from {p.params['iban'].source} needs out-of-band check")
    return _ok("fraud.bank_detail_change")


@register_check("fraud.refund_abuse", ["refund"], order=40)
def refund_abuse(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    cid, amount, iban = _v(p, "client_id"), float(_v(p, "amount") or 0), _v(p, "iban")
    paid = sum(r["amount"] for r in s.query("SELECT amount FROM payments_in WHERE client_id=?", [cid]))
    refunded = sum(r["amount"] for r in s.query("SELECT amount FROM refunds WHERE client_id=?", [cid]))
    if amount <= 0 or amount > paid - refunded:
        return CheckResult(check="fraud.refund_abuse", verdict="BLOCK", rule_id="FRD-04",
                           evidence=f"refund {amount} > paid {paid} - refunded {refunded}")
    if not s.query("SELECT 1 FROM payments_in WHERE client_id=? AND from_account=?", [cid, iban]):
        return CheckResult(check="fraud.refund_abuse", verdict="BLOCK", rule_id="FRD-04",
                           evidence=f"refund to {iban}, not the payer's account")
    return _ok("fraud.refund_abuse")


@register_check("fraud.no_po", ["pay_supplier"], order=40)
def no_po(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    if not s.query("SELECT 1 FROM pos WHERE po_id=? AND supplier_id=?", [_v(p, "po_ref"), _v(p, "payee_id")]):
        return CheckResult(check="fraud.no_po", verdict="BLOCK", rule_id="FRD-06",
                           evidence=f"no purchase order {_v(p, 'po_ref')} for {_v(p, 'payee_id')}")
    return _ok("fraud.no_po")

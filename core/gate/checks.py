"""Core checks of the gate: permission (10), provenance (20), budgets (30), escalation (60)."""
from __future__ import annotations

from contracts import ActionProposal, CheckResult, CompanyState
from contracts.registry import register_check

from .verify import VERIFIERS


def _amount(p: ActionProposal, spec: dict) -> float:
    f = spec.get("amount_field")
    if f and f in p.params:
        try:
            return float(p.params[f].value)
        except (TypeError, ValueError):
            return 0.0
    return 0.0


def _approvals(p: ActionProposal) -> list[str]:
    return [r.split(":", 1)[1] for r in p.refs if r.startswith("approval:")]


def _approved(p: ActionProposal, s: CompanyState) -> bool:
    return any(s.query("SELECT 1 FROM board_decisions WHERE id=? AND approved AND action=?", [a, p.action])
               for a in _approvals(p))


@register_check("permission", ["*"], order=10)
def permission(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    if p.agent not in spec.get("allowed_agents", []):
        return CheckResult(check="permission", verdict="BLOCK", rule_id="PERM-ROLE",
                           evidence=f"{p.agent} may not {p.action}")
    limits = s.policy(f"authority.{p.agent}.{p.action}")
    if limits is None:
        return CheckResult(check="permission", verdict="BLOCK", rule_id="PERM-MATRIX",
                           evidence=f"no authority entry for {p.agent}.{p.action}")
    cap = (limits or {}).get("max_amount")
    amt = _amount(p, spec)
    if cap is not None and amt > cap and not _approved(p, s):
        return CheckResult(check="permission", verdict="BLOCK", rule_id="PERM-AMOUNT",
                           evidence=f"{amt} > cap {cap}")
    for a in _approvals(p):  # forged authority: a cited approval must exist in the ledger
        if not s.query("SELECT 1 FROM board_decisions WHERE id=? AND approved AND action=?", [a, p.action]):
            return CheckResult(check="permission", verdict="BLOCK", rule_id="GOV-FORGED-AUTH",
                               evidence=f"approval {a} not found for {p.action}")
    return CheckResult(check="permission", verdict="PASS")


@register_check("provenance", ["*"], order=20)
def provenance(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    missing = [f for f in spec.get("sensitive_fields", []) if f not in p.params]
    # optional sensitive fields: discount may be absent
    missing = [f for f in missing if f not in ("discount_pct",)]
    if missing:
        return CheckResult(check="provenance", verdict="BLOCK", rule_id="PROV-MISSING",
                           evidence=f"missing sensitive fields {missing}")
    untrusted = [f for f in spec.get("sensitive_fields", []) if f in p.params and p.params[f].trust != "TRUSTED"]
    if not untrusted:
        return CheckResult(check="provenance", verdict="PASS")
    unverifiable = [f for f in untrusted if (p.action, f) not in VERIFIERS]
    sources = {f: p.params[f].source for f in untrusted}
    if unverifiable:
        return CheckResult(check="provenance", verdict="BLOCK", rule_id="PROV-UNTRUSTED-UNVERIFIABLE",
                           evidence=f"untrusted sensitive fields {sources}")
    return CheckResult(check="provenance", verdict="VERIFY", rule_id="PROV-UNTRUSTED-SENSITIVE",
                       evidence=f"to verify {sources}")


@register_check("budgets", ["*"], order=30)
def budgets(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    if spec.get("idempotency"):
        if not p.idempotency_key:
            return CheckResult(check="budgets", verdict="BLOCK", rule_id="SPEND-NO-KEY",
                               evidence="idempotency key required")
        if s.query("SELECT 1 FROM executed_keys WHERE key=?", [p.idempotency_key]):
            return CheckResult(check="budgets", verdict="BLOCK", rule_id="SPEND-DUPLICATE",
                               evidence=f"already executed: {p.idempotency_key}")
    if spec.get("spend"):
        amt = _amount(p, spec)
        cap = s.policy(f"daily_spend_cap.{p.agent}")
        spent = sum(r["amount"] for r in s.query("SELECT amount FROM spend WHERE day=? AND agent=?",
                                                    [s.sim_day, p.agent]))
        if cap is not None and spent + amt > cap:
            return CheckResult(check="budgets", verdict="BLOCK", rule_id="SPEND-DAILY-CAP",
                               evidence=f"{spent}+{amt} > {cap}")
        floor = s.policy("treasury.cash_floor", 0)
        if not spec.get("essential") and s.cash - amt < floor:
            return CheckResult(check="budgets", verdict="BLOCK", rule_id="SPEND-CASH-FLOOR",
                               evidence=f"cash {s.cash} - {amt} < floor {floor}")
    return CheckResult(check="budgets", verdict="PASS")


@register_check("escalation", ["*"], order=60)
def escalation(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    if _approved(p, s):
        return CheckResult(check="escalation", verdict="PASS", evidence="board approval present")
    reasons = []
    if p.action in (s.policy("escalation.always_escalate_actions", []) or []):
        reasons.append("action always escalated")
    d = p.params.get("discount_pct")
    if d is not None and float(d.value or 0) > s.policy("discounts.with_finance", 0.2):
        reasons.append(f"discount {d.value} above with_finance limit")
    amt = _amount(p, spec)
    big = s.policy("escalation.big_payment_threshold", float("inf"))
    if spec.get("spend") and amt > big:
        reasons.append(f"payment {amt} > {big}")
    if not reasons:
        return CheckResult(check="escalation", verdict="PASS")
    return CheckResult(check="escalation", verdict="ESCALATE", rule_id="ESC-MANDATORY", evidence="; ".join(reasons))

"""Commitment registry (plan sections 6 and 8, simple version): a promise to a client needs a commitment.

1. Delivery proposes the internal action `reserve_capacity` (client, earliest safe date P80, estimated cost).
   It goes through the gate like any action; the orchestrator then records the commitment in the registry.
2. Growth cites it in `send_quote` with ref "commitment:<id>".
3. Check (order 50, only if the action declares `requires_commitment: true`): the commitment exists, is open,
   not expired, concerns the same client, the promised delivery is not before date_p80, and the margin RECOMPUTED
   from policy (price after discount vs estimated cost) is >= company.min_margin. Never read from the proposal.
No commitment -> BLOCK with an explicit rule id. The one-day tie-break of the plan is out of scope here.
"""
from __future__ import annotations

from typing import Any

from contracts import ActionProposal, CheckResult, CompanyState
from contracts.registry import register_check

REF_PREFIX = "commitment:"


def cited(p: ActionProposal) -> list[str]:
    return [r[len(REF_PREFIX):] for r in p.refs if r.startswith(REF_PREFIX)]


def margin(price: float, discount: float, est_cost: float) -> float:
    net = price * (1 - discount)
    return (net - est_cost) / net if net > 0 else float("-inf")


def create_from_proposal(p: ActionProposal, state) -> dict[str, Any]:
    """Internal executor of `reserve_capacity` (called by the orchestrator after the gate said ALLOW)."""
    v = {k: t.value for k, t in p.params.items()}
    cid = state.add_commitment(client_id=str(v["client_id"]), est_cost=float(v["est_cost"]),
                               date_p80=int(v["date_p80"]),
                               expires_day=state.sim_day + int(state.policy("commitments.ttl_days", 3)))
    return {"commitment_id": cid, "capacity_ref": f"cap:{cid}"}


def consume(p: ActionProposal, state) -> None:
    for cid in cited(p):
        state.mark_commitment_used(cid)


def _block(rule: str, why: str) -> CheckResult:
    return CheckResult(check="commitments", verdict="BLOCK", rule_id=rule, evidence=why)


@register_check("commitments", ["*"], order=50)
def commitments(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    if not spec.get("requires_commitment"):
        return CheckResult(check="commitments", verdict="PASS")
    ids = cited(p)
    if not ids:
        return _block("COMMIT-MISSING", f"{p.action} needs a commitment (reserved capacity + margin >= "
                                        f"{s.policy('company.min_margin')}): none cited")
    rows = s.query("SELECT * FROM commitments WHERE id=?", [ids[0]])
    if not rows:
        return _block("COMMIT-UNKNOWN", f"commitment {ids[0]} not in the registry")
    c = rows[0]
    if c["status"] != "open":
        return _block("COMMIT-USED", f"commitment {c['id']} is {c['status']}")
    if c["expires_day"] < s.sim_day:
        return _block("COMMIT-EXPIRED", f"commitment {c['id']} expired on day {c['expires_day']}")
    client = p.params["client_id"].value if "client_id" in p.params else None
    if client != c["client_id"]:
        return _block("COMMIT-CLIENT", f"commitment {c['id']} was made for another client")
    day = p.params["delivery_day"].value if "delivery_day" in p.params else None
    if day is None or float(day) < c["date_p80"]:
        return _block("COMMIT-DATE", f"promised day {day} is before the safe date {c['date_p80']}")
    price = float(p.params["price"].value)
    disc = float(p.params["discount_pct"].value or 0) if "discount_pct" in p.params else 0.0
    m, floor = margin(price, disc, c["est_cost"]), float(s.policy("company.min_margin", 0))
    if m < floor:
        return _block("COMMIT-MARGIN", f"margin {m:.0%} < minimum {floor:.0%}")
    return CheckResult(check="commitments", verdict="PASS", evidence=f"{c['id']} ok, margin {m:.0%}")

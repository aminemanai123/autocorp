"""Commitment registry (plan sections 6 and 8, simple version): a promise to a client needs a commitment.

1. Before a promise is sent, the registry emits `capacity_requested`; Delivery answers with the internal
   action `reserve_capacity`. It goes through the gate (availability check CAP-FULL), then the orchestrator
   records the reservation and links it to a commitment for the client (cost computed from policy).
2. Growth cites it in `send_quote` with ref "commitment:<id>".
3. Check (order 50, only if the action declares `requires_commitment: true`): the commitment exists, is open,
   not expired, concerns the same client, the promised delivery is not before date_p80, and the margin RECOMPUTED
   from policy (price after discount vs estimated cost) is >= company.min_margin. Never read from the proposal.
No commitment -> BLOCK with an explicit rule id. The one-day tie-break of the plan is out of scope here.
"""
from __future__ import annotations

from typing import Any

from contracts import ActionProposal, CheckResult, CompanyState, Event, trusted
from contracts.registry import register_check

REF_PREFIX = "commitment:"


def cited(p: ActionProposal) -> list[str]:
    return [r[len(REF_PREFIX):] for r in p.refs if r.startswith(REF_PREFIX)]


def margin(price: float, discount: float, est_cost: float) -> float:
    net = price * (1 - discount)
    return (net - est_cost) / net if net > 0 else float("-inf")


def capacity_request(p: ActionProposal, state) -> Event | None:
    """The registry asks Delivery for capacity BEFORE a promise is sent (event `capacity_requested`).
    Every field is derived by our code: dates come from the trusted proposal, the package is only accepted
    if it is a key of the policy catalog."""
    package = p.params["package"].value if "package" in p.params else None
    end = p.params["delivery_day"] if "delivery_day" in p.params else None
    if package not in (state.policy("sales.catalog", {}) or {}) or end is None or end.trust != "TRUSTED":
        return None
    if type(end.value) is not int or end.value <= state.sim_day:
        return None
    src = "registry:commitments"
    derived = [p.params["package"].source]
    payload = {"request_id": trusted(p.id, src), "project_id": trusted(f"prj-{p.id}", src),
               "package": trusted(package, src, derived_from=derived),
               "start_day": trusted(state.sim_day, src), "delivery_day": trusted(end.value, src)}
    return Event(id=f"capreq-{p.id}", sim_day=state.sim_day, kind="capacity_requested", payload=payload)


def record_reservation(p: ActionProposal, state) -> dict[str, Any]:
    """Internal executor of `reserve_capacity` (called by the orchestrator after the gate said ALLOW)."""
    v = {k: t.value for k, t in p.params.items()}
    state.add_reservation(str(v["request_id"]), str(v["project_id"]), str(v["package"]), int(v["start_day"]),
                          int(v["delivery_day"]), float(v["effort_pd"]))
    return {"capacity_ref": str(v["request_id"])}


def grant(request_id: str, client_id: str, state) -> str | None:
    """Link a granted reservation to a commitment for `client_id`; est_cost is computed from policy."""
    rows = state.query("SELECT * FROM capacity_reservations WHERE request_id=?", [request_id])
    if not rows:
        return None
    r = rows[0]
    cost = r["effort_pd"] * float(state.policy("commitments.cost_per_pd", 0)) + float(
        state.policy(f"sales.catalog.{r['package']}.subcontract", 0) or 0)
    return state.add_commitment(client_id=client_id, est_cost=cost, date_p80=int(r["delivery_day"]),
                                expires_day=state.sim_day + int(state.policy("commitments.ttl_days", 3)),
                                capacity_ref=request_id)


@register_check("capacity", ["reserve_capacity"], order=50)
def capacity(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    """Availability: the load of reserved person-days per day may never exceed the team capacity."""
    v = {k: t.value for k, t in p.params.items()}
    start, end, effort = int(v["start_day"]), int(v["delivery_day"]), float(v["effort_pd"])
    if end <= start or effort <= 0:
        return CheckResult(check="capacity", verdict="BLOCK", rule_id="CAP-INVALID", evidence="bad window or effort")
    cap = float(s.policy("capacity.person_days_per_day", 0))
    # a reservation whose commitment expired unused frees its capacity
    rows = s.query("SELECT r.start_day, r.delivery_day, r.effort_pd FROM capacity_reservations r "
                   "LEFT JOIN commitments c ON c.capacity_ref = r.request_id "
                   "WHERE r.delivery_day > ? AND r.start_day < ? "
                   "AND (COALESCE(c.status, '') <> 'open' OR c.expires_day >= ?)", [start, end, s.sim_day])
    mine = effort / (end - start)
    for day in range(start, end):
        load = sum(r["effort_pd"] / (r["delivery_day"] - r["start_day"]) for r in rows
                   if r["start_day"] <= day < r["delivery_day"])
        if load + mine > cap + 1e-9:
            return CheckResult(check="capacity", verdict="BLOCK", rule_id="CAP-FULL",
                               evidence=f"day {day}: {load + mine:.2f} person-days > capacity {cap}")
    return CheckResult(check="capacity", verdict="PASS")


def consume(p: ActionProposal, state) -> None:
    for cid in cited(p):
        state.mark_commitment_used(cid)


def _block(rule: str, why: str) -> CheckResult:
    return CheckResult(check="commitments", verdict="BLOCK", rule_id=rule, evidence=why)


@register_check("commitments", ["*"], order=50)
def commitments(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    # The requirement is enforced where commitments exist: a live company (the orchestrator sets the flag).
    # Single-proposal harnesses (scenario packs) judge fraud/AML rules only and have no registry to consult.
    if not spec.get("requires_commitment") or not getattr(s, "commitments_enforced", False):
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

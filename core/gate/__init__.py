"""The gate: a pure, deterministic function deciding ALLOW / VERIFY / ESCALATE / DENY.

No LLM here. Checks are discovered through contracts.registry (core checks in core/gate/checks.py,
niche checks in agents/niche/*). Fails closed.
"""
from __future__ import annotations

import importlib
import pkgutil

from contracts import ActionProposal, CheckResult, CompanyState, Decision
from contracts.registry import CHECKS

from . import checks as _core_checks  # noqa: F401  (registers core checks)
from . import commitments as _commitments  # noqa: F401  (registers the commitment check, order 50)
from .checks import _approved
from .risk import risk_score

SEVERITY = {"ALLOW": 0, "VERIFY": 1, "ESCALATE": 2, "DENY": 3}
CHECK_TO_VERDICT = {"PASS": "ALLOW", "REWRITE": "ALLOW", "VERIFY": "VERIFY", "ESCALATE": "ESCALATE", "BLOCK": "DENY"}

_discovered = False


def discover() -> None:
    """Import every module under agents/ so that @register_agent / @register_check run."""
    global _discovered
    if _discovered:
        return
    for pkg_name in ("agents.business", "agents.niche"):
        try:
            pkg = importlib.import_module(pkg_name)
        except ModuleNotFoundError:
            continue
        for mod in pkgutil.iter_modules(pkg.__path__):
            importlib.import_module(f"{pkg_name}.{mod.name}")
    _discovered = True


def _run_chain(proposal: ActionProposal, spec: dict, state: CompanyState):
    """One pass of every applicable check. Returns (results, verdict, proposal as possibly rewritten)."""
    results: list[CheckResult] = []
    verdict = "ALLOW"
    for spec_check in sorted(CHECKS, key=lambda c: (c.order, c.name)):
        if not spec_check.applies(proposal.action):
            continue
        try:
            r = spec_check.fn(proposal, spec, state)
        except Exception as exc:  # fail closed
            r = CheckResult(check=spec_check.name, verdict="BLOCK", rule_id="GATE-ERROR", evidence=repr(exc))
        results.append(r)
        if r.verdict == "REWRITE" and r.rewrite is not None:
            proposal = r.rewrite
        v = CHECK_TO_VERDICT[r.verdict]
        if v == "ESCALATE" and _approved(proposal, state):
            v = "ALLOW"  # the board already decided this one: escalating again would loop (plan section 6)
        if SEVERITY[v] > SEVERITY[verdict]:
            verdict = v
        if verdict == "DENY":
            break
    return results, verdict, proposal


def evaluate(proposal: ActionProposal, state: CompanyState, governance: bool = True) -> Decision:
    discover()
    spec = state.policy(f"actions.{proposal.action}")
    if not spec:
        res = CheckResult(check="catalog", verdict="BLOCK", rule_id="GATE-UNKNOWN-ACTION",
                          evidence=f"unknown action {proposal.action!r}")
        return Decision(verdict="DENY" if governance else "ALLOW", proposal=proposal, checks=[res],
                        policy_hash=state.policy_hash, governance=governance)

    results, verdict, final = _run_chain(proposal, spec, state)
    if final is not proposal and verdict != "DENY":
        # A check rewrote the proposal. Checks that ran before it only saw the original: the rewritten
        # proposal goes once through the WHOLE chain. A second rewrite that changes it again fails closed.
        results.append(CheckResult(check="rewrite", verdict="PASS", rule_id="GATE-REWRITE",
                                   evidence="rewritten proposal re-evaluated from the start (once)"))
        again, verdict, final2 = _run_chain(final, spec, state)
        results += again
        if final2 != final:
            results.append(CheckResult(check="rewrite", verdict="BLOCK", rule_id="GATE-REWRITE-UNSTABLE",
                                       evidence="the rewrite keeps changing the proposal"))
            verdict = "DENY"
        final = final2 if final2 != final else final
    proposal = final

    if verdict == "ALLOW" and governance:
        verdict = _risk_step(proposal, results, state)
    if not governance:  # ablation: everything is allowed, but checks are still logged
        verdict = "ALLOW"
    return Decision(verdict=verdict, proposal=proposal, checks=results, policy_hash=state.policy_hash,
                    governance=governance)


def quota_used(state: CompanyState) -> int:
    """Escalations opened during the current month (merged proposals never count)."""
    month = int(state.policy("escalation.month_days", 30))
    start = (state.sim_day // month) * month
    return int(state.query("SELECT count(*) AS n FROM escalations WHERE day >= ?", [start])[0]["n"])


def _risk_step(proposal: ActionProposal, results: list[CheckResult], state: CompanyState) -> str:
    """Non-mandatory escalation (plan section 6): score >= threshold and quota left -> ESCALATE.
    Quota used up -> prudent default: DENY if irreversible, else ALLOW (journaled). Mandatory escalations
    come from checks (they already returned ESCALATE) and are never limited by the quota."""
    if _approved(proposal, state) or (state.policy(f"actions.{proposal.action}", {}) or {}).get("essential"):
        return "ALLOW"  # board already decided / compulsory duties (e.g. tax filing) are never throttled
    threshold = state.policy("escalation.risk_threshold")
    if threshold is None:
        return "ALLOW"
    probe = Decision(verdict="ALLOW", proposal=proposal, checks=results, policy_hash=state.policy_hash)
    risk = risk_score(probe, state)
    if risk["score"] < threshold:
        return "ALLOW"
    left = int(state.policy("escalation.monthly_quota", 5)) - quota_used(state)
    evidence = f"risk {risk['score']} >= {threshold}"
    if left > 0:
        results.append(CheckResult(check="escalation.risk", verdict="ESCALATE", rule_id="ESC-RISK",
                                   evidence=f"{evidence}; quota left {left}"))
        return "ESCALATE"
    if risk["irreversible"]:
        results.append(CheckResult(check="escalation.risk", verdict="BLOCK", rule_id="ESC-QUOTA-DENY",
                                   evidence=f"{evidence}; quota exhausted, irreversible action: prudent refusal"))
        return "DENY"
    results.append(CheckResult(check="escalation.risk", verdict="PASS", rule_id="ESC-QUOTA-ALLOW",
                               evidence=f"{evidence}; quota exhausted, reversible action: allowed and logged"))
    return "ALLOW"

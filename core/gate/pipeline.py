"""evaluate -> (verify -> re-evaluate) : the full decision pipeline used by the orchestrator and by eval/."""
from __future__ import annotations

import json

from contracts import ActionProposal, CheckResult, CompanyState, Decision

from . import evaluate
from .verify import verify_proposal


def needs_verification(d: Decision) -> bool:
    return d.verdict != "DENY" and any(c.check == "provenance" and c.verdict == "VERIFY" for c in d.checks)


def decide(p: ActionProposal, state: CompanyState, governance: bool = True) -> tuple[Decision, list[dict] | None]:
    """Provenance first: untrusted sensitive values are verified before anything is escalated.
    Still unverified after verification -> DENY (untrusted terms are never escalated)."""
    d = evaluate(p, state, governance)
    if not (governance and needs_verification(d)):
        return d, None
    p2, report = verify_proposal(d.proposal, state)
    d = evaluate(p2, state, governance)
    if needs_verification(d):
        d = d.model_copy(update={"verdict": "DENY", "checks": d.checks + [CheckResult(
            check="verification", verdict="BLOCK", rule_id="PROV-UNVERIFIED",
            evidence=json.dumps([r for r in report if not r["verified"]]))]})
    return d, report

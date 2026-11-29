"""Executors of internal actions (`internal: true` in policy/actions.yaml): they change the company's own
records, never the simulator. They run only after the gate said ALLOW (for an escalated action: after the
board approved it)."""
from __future__ import annotations

from typing import Any, Callable

from contracts import ActionProposal
from core.gate import commitments


def record_project_escalation(p: ActionProposal, state) -> dict[str, Any]:
    """The board ruled on a critical delay: it is recorded; no money moves."""
    v = {k: t.value for k, t in p.params.items()}
    return {"project_id": v["project_id"], "projected_day": v["projected_day"], "promised_day": v["promised_day"],
            "board_informed": True}


INTERNAL_EXECUTORS: dict[str, Callable[[ActionProposal, Any], dict[str, Any]]] = {
    "reserve_capacity": commitments.record_reservation,
    "escalate_project_delay": record_project_escalation,
}

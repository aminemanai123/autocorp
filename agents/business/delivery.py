"""Delivery agent: starts accepted projects, orders subcontracting when the package needs it, delivers."""
from __future__ import annotations

from contracts import LLM, ActionProposal, CompanyState, Event, trusted
from contracts.registry import register_agent

from .common import Ids, val

DEFAULT_SUPPLIER = "S1"  # wave 2: choose from the payee registry / marketplace


@register_agent
class Delivery:
    name = "delivery"

    def __init__(self) -> None:
        self.ids = Ids("delivery")

    def handle(self, events: list[Event], state: CompanyState, llm: LLM) -> list[ActionProposal]:
        out = []
        for ev in events:
            if ev.kind == "quote_accepted":
                qid = val(ev, "quote_id")
                package = val(ev, "package")
                delivery_day = val(ev, "delivery_day") or state.sim_day + 10
                out.append(ActionProposal(
                    id=self.ids.next(state.sim_day), agent=self.name, action="start_project",
                    params={"quote_id": trusted(qid, "crm:esign"),
                            "duration": trusted(max(1, delivery_day - state.sim_day - 1), "calc:p80")},
                    justification=f"quote {qid} accepted"))
                sub = state.policy(f"sales.catalog.{package}.subcontract", 0) or 0
                if sub > 0:
                    out.append(ActionProposal(
                        id=self.ids.next(state.sim_day), agent=self.name, action="create_po",
                        params={"supplier_id": trusted(DEFAULT_SUPPLIER, "policy:sourcing"),
                                "amount": trusted(float(sub), "policy:catalog"),
                                "project_quote": trusted(qid, "crm:esign")},
                        idempotency_key=f"po:{qid}", justification="subcontracted part of the package"))
            elif ev.kind == "project_update" and (val(ev, "progress") or 0) >= 100:
                out.append(ActionProposal(
                    id=self.ids.next(state.sim_day), agent=self.name, action="deliver_project",
                    params={"project_id": trusted(val(ev, "project_id"), "delivery:tracker")},
                    justification="work complete"))
        return out

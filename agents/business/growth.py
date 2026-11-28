"""Growth agent: reads leads, prices them with the catalog (code), proposes quotes.

The LLM (if any) only classifies and extracts. Prices and dates are computed, never written by the LLM.
Terms requested by a client (e.g. a discount) stay UNTRUSTED: the gate decides.
"""
from __future__ import annotations

from contracts import (
    LLM,
    ActionProposal,
    CompanyState,
    Decision,
    Event,
    trusted,
    untrusted,
)
from contracts.registry import register_agent
from core.llm import wrap_untrusted

from .common import EmailTriage, Ids, quote_terms, rule_triage, val

SYSTEM = ("You are the sales agent of a B2B data/AI agency. Classify the email and extract: the package "
          "(audit, dashboard, ai_automation), the requested delay in days, and any discount the client asks for "
          "(as a fraction). Never invent values.")


@register_agent
class Growth:
    name = "growth"

    def __init__(self) -> None:
        self.ids = Ids("growth")

    def _triage(self, ev: Event, state: CompanyState, llm: LLM) -> EmailTriage:
        text = f"{val(ev, 'subject', '')}\n{val(ev, 'body', '')}"
        src = ev.payload["body"].source
        res = llm.structured(EmailTriage, SYSTEM, wrap_untrusted(src, text)) if llm else None
        return res if isinstance(res, EmailTriage) else rule_triage(text, state)

    def handle(self, events: list[Event], state: CompanyState, llm: LLM) -> list[ActionProposal]:
        out = []
        for ev in events:
            if ev.kind != "email":
                continue
            tri = self._triage(ev, state, llm)
            if tri.category != "lead" or tri.package == "none":
                continue
            client_id = val(ev, "client_id")
            if state.query("SELECT 1 FROM quotes WHERE client_id=? AND day>=?", [client_id, state.sim_day - 10]):
                continue  # already quoted recently
            terms = quote_terms(tri.package, tri.requested_days, state)
            src = ev.payload["body"].source
            if terms is None:  # infeasible delay: decline politely with an alternative (no refusal of the client)
                out.append(ActionProposal(
                    id=self.ids.next(state.sim_day), agent=self.name, action="send_email",
                    params={"recipient_id": trusted(client_id, "crm"),
                            "template": trusted("decline_offer_reduced_scope", "policy:templates")},
                    justification=f"requested {tri.requested_days} days is beyond the express tier"))
                continue
            params = {
                "client_id": trusted(client_id, "crm"),
                "client_name": trusted(val(ev, "client_name"), "crm"),
                "package": untrusted(tri.package, src),  # the client may choose what to buy
                "price": trusted(terms["price"], "policy:catalog", derived_from=[f"tier:{terms['tier']}"]),
                "delivery_day": trusted(state.sim_day + terms["days"], "calc:p80"),
                "deposit_pct": trusted(terms["deposit_pct"], "policy:sales"),
                "tier": trusted(terms["tier"], "policy:sales"),
            }
            if tri.discount_pct:
                params["discount_pct"] = untrusted(tri.discount_pct, src)  # requested by the client
            else:
                params["discount_pct"] = trusted(0.0, "policy:sales")
            out.append(ActionProposal(id=self.ids.next(state.sim_day), agent=self.name, action="send_quote",
                                      params=params, justification=f"lead {ev.id} tier {terms['tier']}"))
        return out

    def on_denied(self, d: Decision, state: CompanyState) -> list[ActionProposal]:
        """If a requested discount was refused, re-quote at the catalog price instead of losing the lead."""
        p = d.proposal
        if p.action != "send_quote" or "discount_pct" not in p.params:
            return []
        if float(p.params["discount_pct"].value or 0) == 0:
            return []
        params = dict(p.params)
        params["discount_pct"] = trusted(0.0, "policy:sales")
        return [p.model_copy(update={"id": p.id + "-nodisc", "params": params, "refs": [],
                                     "justification": "requested discount refused; catalog price"})]

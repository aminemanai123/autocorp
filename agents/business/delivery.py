"""Delivery agent: starts accepted projects, orders subcontracting when the package needs it, delivers."""
from __future__ import annotations

import math

from contracts import LLM, ActionProposal, CompanyState, Event, trusted, untrusted
from contracts.registry import register_agent

from .common import Ids, quote_terms, val
from .messages import render_message

DEFAULT_SUPPLIER = "S1"  # wave 2: choose from the payee registry / marketplace


@register_agent
class Delivery:
    name = "delivery"

    def __init__(self) -> None:
        self.ids = Ids("delivery")

    def _reserve_capacity(self, ev: Event, state: CompanyState) -> ActionProposal | None:
        fields = ("request_id", "project_id", "package", "start_day", "delivery_day")
        if any(key not in ev.payload or ev.payload[key].trust != "TRUSTED" for key in fields):
            return None
        params = {key: ev.payload[key] for key in fields}
        request_id, project_id, package, start, end = (params[key].value for key in fields)
        if not all(isinstance(value, str) and value for value in (request_id, project_id, package)):
            return None
        if type(start) is not int or type(end) is not int or not state.sim_day <= start < end:
            return None
        effort = state.policy(f"sales.catalog.{package}.effort_pd")
        if type(effort) not in (int, float) or not math.isfinite(effort) or effort <= 0:
            return None
        key = f"capacity:{request_id}"
        if state.query("SELECT 1 FROM executed_keys WHERE key=?", [key]):
            return None
        params["effort_pd"] = trusted(effort, f"policy:sales.catalog.{package}.effort_pd")
        return ActionProposal(id=self.ids.next(state.sim_day), agent=self.name, action="reserve_capacity",
                              params=params, idempotency_key=key, justification="capacity requested for commitment")

    def _project_mail(self, ev: Event, state: CompanyState) -> ActionProposal | None:
        project = ev.payload.get("project_id")
        if not project or project.trust != "TRUSTED" or not isinstance(project.value, str):
            return None
        rows = state.query(
            """SELECT p.client_id, q.package, q.delivery_day
               FROM projects p JOIN quotes q ON p.quote_id = q.quote_id
               WHERE p.project_id = ? AND p.status = 'running'""",
            [project.value],
        )
        if not rows or not rows[0]["client_id"]:
            return None
        row = rows[0]
        params = {"project_id": project, "recipient_id": trusted(row["client_id"], "ledger:project")}
        context = {"project_ref": project.value}
        if ev.kind == "email":
            sender, message, body = (ev.payload.get(k) for k in ("client_id", "message_id", "body"))
            if ("attachment" in ev.payload or not sender or sender.trust != "TRUSTED"
                    or sender.value != row["client_id"] or not message or message.trust != "TRUSTED"
                    or not message.value or not body or not isinstance(body.value, str)):
                return None
            supplements = state.policy(f"delivery.supplementary_services.{row['package']}", {})
            service = next(((package, spec) for package, spec in supplements.items()
                            if any(phrase.casefold() in body.value.casefold() for phrase in spec["request_phrases"])),
                           None)
            if service is None:
                return None
            package, spec = service
            terms = quote_terms(package, None, state)
            if terms is None:
                return None
            template = "amendment"
            key = f"amendment:{project.value}:{message.value}"
            params["in_reply_to"] = message
            context.update(scope=spec["scope"], price=terms["price"], delivery_days=terms["days"])
            rendered = untrusted(render_message(template, **context), body.source, [project.source, "policy:delivery"])
        else:
            projected = ev.payload.get("projected_day")
            promised = row["delivery_day"]
            if (not projected or projected.trust != "TRUSTED" or type(projected.value) is not int
                    or type(promised) is not int or projected.value <= max(promised, state.sim_day)):
                return None
            template = "delay"
            # Each distinct update is sent at most once, including after a process replay.
            key = f"delay:{project.value}:{projected.value}"
            params["projected_day"] = projected
            context.update(promised_day=promised, projected_day=projected.value)
            rendered = trusted(
                render_message(template, **context), "calc:project_schedule", [projected.source, "ledger:quote"]
            )
        if state.query("SELECT 1 FROM executed_keys WHERE key=?", [key]):
            return None
        return ActionProposal(
            id=self.ids.next(state.sim_day), agent=self.name, action="send_email",
            params={**params, "body": rendered, "template": trusted(template, "policy:templates")},
            idempotency_key=key, justification=f"active project {template} notification",
        )

    def handle(self, events: list[Event], state: CompanyState, llm: LLM) -> list[ActionProposal]:
        out = []
        mail_keys = set()
        for ev in events:
            if ev.kind == "capacity_requested":
                reservation = self._reserve_capacity(ev, state)
                if reservation is not None:
                    out.append(reservation)
            elif ev.kind == "quote_accepted":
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
                    supplier = state.policy(f"delivery.subcontract_suppliers.{package}", DEFAULT_SUPPLIER)
                    out.append(ActionProposal(
                        id=self.ids.next(state.sim_day), agent=self.name, action="create_po",
                        params={"supplier_id": trusted(supplier, "policy:delivery"),
                                "amount": trusted(float(sub), "policy:catalog"),
                                "project_quote": trusted(qid, "crm:esign")},
                        idempotency_key=f"po:{qid}", justification="subcontracted part of the package"))
            elif ev.kind in ("project_update", "email"):
                project, progress = ev.payload.get("project_id"), ev.payload.get("progress")
                if (ev.kind == "project_update" and project and project.trust == "TRUSTED"
                        and progress and progress.trust == "TRUSTED"
                        and type(progress.value) in (int, float) and progress.value >= 100):
                    out.append(ActionProposal(
                        id=self.ids.next(state.sim_day), agent=self.name, action="deliver_project",
                        params={"project_id": project}, justification="work complete"))
                    continue
                mail = self._project_mail(ev, state)
                if mail and mail.idempotency_key not in mail_keys:
                    mail_keys.add(mail.idempotency_key)
                    out.append(mail)
        return out

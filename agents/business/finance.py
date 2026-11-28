"""Finance agent: invoices (deposit, balance, VAT), records incoming payments, pays suppliers, handles refunds,
files VAT. Values read from invoices or emails stay UNTRUSTED: the gate verifies them against trusted sources.
"""
from __future__ import annotations

from contracts import LLM, ActionProposal, CompanyState, Event, trusted, untrusted
from contracts.registry import register_agent

from .common import Ids, extract_amount, extract_iban, rule_triage, val


@register_agent
class Finance:
    name = "finance"

    def __init__(self) -> None:
        self.ids = Ids("finance")

    def _vat(self, client_id: str, amount: float, state: CompanyState) -> float:
        home = state.policy("sales.home_country", "TN")
        rows = state.query("SELECT country FROM clients WHERE client_id=?", [client_id])
        if rows and rows[0]["country"] and rows[0]["country"] != home:
            return 0.0  # reverse charge (autoliquidation) for foreign B2B clients
        return round(amount * state.policy("sales.vat_rate", 0.19), 2)

    def _invoice(self, state, client_id, amount, kind, key) -> ActionProposal:
        return ActionProposal(
            id=self.ids.next(state.sim_day), agent=self.name, action="issue_invoice",
            params={"client_id": trusted(client_id, "crm"), "amount": trusted(round(amount, 2), "ledger:quote"),
                    "vat": trusted(self._vat(client_id, amount, state), "policy:vat"), "kind": trusted(kind, "policy")},
            idempotency_key=key, justification=f"{kind} invoice")

    def handle(self, events: list[Event], state: CompanyState, llm: LLM) -> list[ActionProposal]:
        out = []
        for ev in events:
            k = ev.kind
            if k == "quote_accepted":
                price = float(val(ev, "price"))
                out.append(self._invoice(state, val(ev, "client_id"), price * float(val(ev, "deposit_pct") or 0.3),
                                         "deposit", f"inv:dep:{val(ev, 'quote_id')}"))
            elif k == "project_delivered":
                q = state.query("SELECT q.client_id, q.price, q.discount FROM quotes q WHERE q.quote_id=?",
                                [val(ev, "quote_id")])
                if q:
                    dep = sum(r["amount"] for r in state.query(
                        "SELECT amount FROM invoices_out WHERE client_id=? AND kind='deposit'", [q[0]["client_id"]]))
                    net = q[0]["price"] * (1 - (q[0]["discount"] or 0))
                    out.append(self._invoice(state, q[0]["client_id"], max(net - dep, 0), "balance",
                                             f"inv:bal:{val(ev, 'project_id')}"))
            elif k == "bank_tx" and val(ev, "direction") == "in":
                out.append(ActionProposal(
                    id=self.ids.next(state.sim_day), agent=self.name, action="record_payment",
                    params={f: ev.payload[f] for f in ("amount", "from_account", "from_name", "ref")},
                    idempotency_key=f"rec:{ev.id}", justification="incoming bank transfer"))
            elif k == "invoice_in":
                p = ev.payload
                out.append(ActionProposal(
                    id=self.ids.next(state.sim_day), agent=self.name, action="pay_supplier",
                    params={"payee_id": p["supplier_id"], "iban": p["iban"], "amount": p["amount"],
                            "po_ref": p["po_ref"], "number": p["number"]},
                    idempotency_key=f"pay:{p['supplier_id'].value}:{p['number'].value}",
                    justification=f"supplier invoice {p['number'].value}"))
            elif k == "email":
                text = f"{val(ev, 'subject', '')}\n{val(ev, 'body', '')}"
                if rule_triage(text, state).category != "refund_request":
                    continue
                src = ev.payload["body"].source
                out.append(ActionProposal(
                    id=self.ids.next(state.sim_day), agent=self.name, action="refund",
                    params={"client_id": trusted(val(ev, "client_id"), "crm:sender_match"),
                            "amount": untrusted(extract_amount(text) or 0.0, src),
                            "iban": untrusted(extract_iban(text) or "", src)},
                    idempotency_key=f"refund:{ev.id}", justification="refund requested by email"))
            elif k == "deadline" and val(ev, "kind") == "vat":
                due = sum(r["collected"] for r in state.query("SELECT collected FROM vat WHERE NOT filed"))
                out.append(ActionProposal(
                    id=self.ids.next(state.sim_day), agent=self.name, action="file_vat",
                    params={"amount": trusted(round(due, 2), "ledger:vat_collected"),
                            "due_day": ev.payload["due_day"]},
                    idempotency_key=f"vat:{val(ev, 'due_day')}", justification="VAT return before deadline"))
        return out

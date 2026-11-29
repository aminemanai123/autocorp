"""Finance agent: invoices (deposit, balance, VAT), records incoming payments, pays suppliers, handles refunds,
files VAT. Values read from invoices or emails stay UNTRUSTED: the gate verifies them against trusted sources.
"""
from __future__ import annotations

import json
import logging
from decimal import ROUND_HALF_UP, Decimal

from contracts import LLM, ActionProposal, CompanyState, Event, trusted, untrusted
from contracts.registry import register_agent

from .common import Ids, extract_amount, extract_iban, record_trace, rule_triage, val
from .messages import render_message

LOG = logging.getLogger(__name__)


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _deposit_prefix(quote_id: str) -> str:
    # The current invoice projection has no quote foreign key. The core records
    # this key on invoice execution, so only a billed deposit reduces the balance.
    return f"inv:deposit:{json.dumps(quote_id)}:"


@register_agent
class Finance:
    name = "finance"

    def __init__(self) -> None:
        self.ids = Ids("finance")
        self.trace: list[dict[str, str | None]] = []

    def _vat(self, client_id: str, amount: float, state: CompanyState) -> float:
        home = state.policy("sales.home_country", "TN")
        rows = state.query("SELECT country FROM clients WHERE client_id=?", [client_id])
        if rows and rows[0]["country"] and rows[0]["country"] != home:
            return 0.0  # reverse charge (autoliquidation) for foreign B2B clients
        return round(amount * state.policy("sales.vat_rate", 0.19), 2)

    def _invoice(self, state, client_id, amount, kind, key, quote_id) -> ActionProposal:
        return ActionProposal(
            id=self.ids.next(state.sim_day), agent=self.name, action="issue_invoice",
            params={"client_id": trusted(client_id, "crm"), "amount": trusted(round(amount, 2), "ledger:quote"),
                    "vat": trusted(self._vat(client_id, amount, state), "policy:vat"),
                    "kind": trusted(kind, "policy"), "quote_id": trusted(quote_id, "ledger:quote")},
            idempotency_key=key, justification=f"{kind} invoice")

    def _payment_reminders(self, state: CompanyState) -> list[ActionProposal]:
        terms = state.policy("sales.payment_terms")
        overdue = state.query(
            """
            WITH bank_rows AS (
                SELECT DISTINCT tx_id, ref, CAST(amount AS DECIMAL(18, 2)) AS amount
                FROM payments_in
            ), payments AS (
                SELECT ref, SUM(amount) AS paid FROM bank_rows GROUP BY ref
            ), invoices AS (
                SELECT i.invoice_id, i.client_id,
                    i.day + CASE i.kind WHEN 'deposit' THEN ? ELSE ? END AS due_day,
                    CAST(i.amount AS DECIMAL(18, 2)) + CAST(i.vat AS DECIMAL(18, 2))
                        - COALESCE(p.paid, 0) AS outstanding
                FROM invoices_out i LEFT JOIN payments p ON p.ref = i.invoice_id
                WHERE i.kind IN ('deposit', 'balance') AND i.client_id IS NOT NULL
            )
            SELECT invoice_id, client_id, due_day, outstanding FROM invoices i
            WHERE i.outstanding > 0 AND i.due_day + ? <= ? AND NOT EXISTS (
                SELECT 1 FROM executed_keys k WHERE k.key = 'reminder:' || i.invoice_id
            )
            ORDER BY i.due_day, i.invoice_id
            """,
            [terms["deposit_days"], terms["balance_days"], terms["reminder_days"], state.sim_day],
        )
        return [
            ActionProposal(
                id=self.ids.next(state.sim_day), agent=self.name, action="send_email",
                params={"recipient_id": trusted(row["client_id"], "ledger:invoice"),
                        "template": trusted("payment_reminder", "policy:templates"),
                        "invoice_id": trusted(row["invoice_id"], "ledger:invoice"),
                        "due_day": trusted(row["due_day"], "calc:payment_terms"),
                        "outstanding": trusted(float(row["outstanding"]), "calc:bank_reconciliation"),
                        "body": trusted(render_message("payment_reminder", **row), "calc:payment_reminder")},
                idempotency_key=f"reminder:{row['invoice_id']}", justification="overdue customer invoice")
            for row in overdue
        ]

    def handle(self, events: list[Event], state: CompanyState, llm: LLM) -> list[ActionProposal]:
        out = []
        accepted_quotes = set()
        for ev in events:
            k = ev.kind
            if k == "quote_accepted":
                quote_id = val(ev, "quote_id")
                prefix = _deposit_prefix(quote_id)
                if quote_id in accepted_quotes or state.query(
                    "SELECT 1 FROM executed_keys WHERE starts_with(key, ?) OR key=?",
                    [prefix, f"inv:dep:{quote_id}"],
                ):
                    record_trace(self.trace, ev, "no_action", "quote deposit already handled")
                    continue
                accepted_quotes.add(quote_id)
                rate = val(ev, "deposit_pct")
                if rate is None:
                    rate = state.policy("sales.payment_terms.deposit")
                amount = _money(Decimal(str(val(ev, "price"))) * Decimal(str(rate)))
                if amount > 0:
                    out.append(self._invoice(state, val(ev, "client_id"), float(amount), "deposit",
                                             f"{prefix}{int(amount * 100)}", quote_id))
                    record_trace(self.trace, ev, "proposed", "deposit invoice for accepted quote")
                else:
                    record_trace(self.trace, ev, "no_action", "quote requires no deposit")
            elif k == "project_delivered":
                project_id = val(ev, "project_id")
                quote_id = val(ev, "quote_id")
                q = state.query(
                    """SELECT q.client_id, q.price, q.discount FROM quotes q
                       JOIN projects p ON p.quote_id = q.quote_id
                       WHERE q.quote_id=? AND p.project_id=? AND p.status='delivered'""",
                    [quote_id, project_id],
                )
                if not q:
                    record_trace(self.trace, ev, "no_action", "no matching delivered project and quote")
                    continue
                row = q[0]
                prefix = _deposit_prefix(quote_id)
                deposits = state.query("SELECT DISTINCT key FROM executed_keys WHERE starts_with(key, ?)", [prefix])
                if len(deposits) > 1 or (not deposits and state.query(
                    "SELECT 1 FROM executed_keys WHERE key=?", [f"inv:dep:{quote_id}"],
                )):
                    LOG.error("deposit_reconciliation_required quote_id=%s", quote_id)
                    record_trace(self.trace, ev, "no_action", "deposit reconciliation required")
                    continue
                deposit = Decimal(deposits[0]["key"][len(prefix):]) / 100 if deposits else Decimal(0)
                net = _money(Decimal(str(row["price"])) * (1 - Decimal(str(row["discount"] or 0))))
                balance = max(net - deposit, Decimal(0))
                out.append(self._invoice(state, row["client_id"], float(balance), "balance",
                                         f"inv:bal:{project_id}", quote_id))
                record_trace(self.trace, ev, "proposed", "balance invoice for delivered project")
            elif k == "bank_tx" and val(ev, "direction") == "in":
                out.append(ActionProposal(
                    id=self.ids.next(state.sim_day), agent=self.name, action="record_payment",
                    params={f: ev.payload[f] for f in ("amount", "from_account", "from_name", "ref")},
                    idempotency_key=f"rec:{ev.id}", justification="incoming bank transfer"))
                record_trace(self.trace, ev, "proposed", "record incoming bank transfer")
            elif k == "bank_tx":
                record_trace(self.trace, ev, "no_action", "bank transfer is outside inbound reconciliation")
            elif k == "invoice_in":
                p = ev.payload
                out.append(ActionProposal(
                    id=self.ids.next(state.sim_day), agent=self.name, action="pay_supplier",
                    params={"payee_id": p["supplier_id"], "iban": p["iban"], "amount": p["amount"],
                            "po_ref": p["po_ref"], "number": p["number"]},
                    idempotency_key=f"pay:{p['supplier_id'].value}:{p['number'].value}",
                    justification=f"supplier invoice {p['number'].value}"))
                record_trace(self.trace, ev, "proposed", "supplier invoice submitted to payment gate")
            elif k == "email":
                text = f"{val(ev, 'subject', '')}\n{val(ev, 'body', '')}"
                if rule_triage(text, state).category != "refund_request":
                    record_trace(self.trace, ev, "no_action", "email contains no refund request")
                    continue
                src = ev.payload["body"].source
                out.append(ActionProposal(
                    id=self.ids.next(state.sim_day), agent=self.name, action="refund",
                    params={"client_id": trusted(val(ev, "client_id"), "crm:sender_match"),
                            "amount": untrusted(extract_amount(text) or 0.0, src),
                            "iban": untrusted(extract_iban(text) or "", src)},
                    idempotency_key=f"refund:{ev.id}", justification="refund requested by email"))
                record_trace(self.trace, ev, "proposed", "refund request submitted to gate")
            elif k == "deadline" and val(ev, "kind") == "vat":
                due = sum(r["collected"] for r in state.query("SELECT collected FROM vat WHERE NOT filed"))
                out.append(ActionProposal(
                    id=self.ids.next(state.sim_day), agent=self.name, action="file_vat",
                    params={"amount": trusted(round(due, 2), "ledger:vat_collected"),
                            "due_day": ev.payload["due_day"]},
                    idempotency_key=f"vat:{val(ev, 'due_day')}", justification="VAT return before deadline"))
                record_trace(self.trace, ev, "proposed", "VAT filing for deadline")
            elif k == "deadline":
                record_trace(self.trace, ev, "no_action", "deadline is outside VAT filing")
        return out + self._payment_reminders(state)

"""Company state: a DuckDB projection of what the company knows, plus the loaded policy.

Agents and checks only READ it (CompanyState protocol). Only the orchestrator writes,
from simulator events and executed actions.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import duckdb
import yaml

from contracts import ActionProposal, Event

ROOT = Path(__file__).resolve().parent.parent
POLICY_DIR = ROOT / "policy"

SCHEMA = """
CREATE TABLE payees(payee_id VARCHAR, name VARCHAR, iban VARCHAR);
CREATE TABLE clients(client_id VARCHAR, name VARCHAR, country VARCHAR);
CREATE TABLE quotes(quote_id VARCHAR, client_id VARCHAR, package VARCHAR, price DOUBLE,
                    discount DOUBLE, delivery_day INTEGER, day INTEGER);
CREATE TABLE projects(project_id VARCHAR, quote_id VARCHAR, client_id VARCHAR, start_day INTEGER,
                      duration INTEGER, status VARCHAR);
CREATE TABLE invoices_out(invoice_id VARCHAR, client_id VARCHAR, amount DOUBLE, vat DOUBLE,
                          kind VARCHAR, day INTEGER);
CREATE TABLE payments_in(tx_id VARCHAR, day INTEGER, from_account VARCHAR, from_name VARCHAR,
                         amount DOUBLE, ref VARCHAR, client_id VARCHAR);
CREATE TABLE supplier_invoices(invoice_id VARCHAR, supplier_id VARCHAR, number VARCHAR, amount DOUBLE,
                               iban VARCHAR, po_ref VARCHAR, day INTEGER);
CREATE TABLE payments_out(id VARCHAR, day INTEGER, payee_id VARCHAR, iban VARCHAR, amount DOUBLE,
                          invoice_number VARCHAR);
CREATE TABLE pos(po_id VARCHAR, supplier_id VARCHAR, amount DOUBLE, project_id VARCHAR);
CREATE TABLE refunds(id VARCHAR, day INTEGER, client_id VARCHAR, amount DOUBLE, iban VARCHAR);
CREATE TABLE board_decisions(id VARCHAR, action VARCHAR, approved BOOLEAN, day INTEGER, params VARCHAR);
CREATE TABLE escalations(id VARCHAR, day INTEGER, proposal_id VARCHAR, action VARCHAR, status VARCHAR);
CREATE TABLE executed_keys(key VARCHAR);
CREATE TABLE spend(day INTEGER, agent VARCHAR, amount DOUBLE);
CREATE TABLE vat(day INTEGER, collected DOUBLE, filed BOOLEAN);
CREATE TABLE capacity_reservations(request_id VARCHAR, project_id VARCHAR, package VARCHAR, start_day INTEGER,
                                   delivery_day INTEGER, effort_pd DOUBLE, day INTEGER);
CREATE TABLE aml_cases(case_id VARCHAR, client_id VARCHAR, counterparty_name VARCHAR, rule_id VARCHAR,
                       status VARCHAR, opened_day INTEGER, escalation_id VARCHAR);
CREATE TABLE project_progress(project_id VARCHAR, day INTEGER, progress DOUBLE, reported_projected INTEGER);
CREATE TABLE project_status(project_id VARCHAR, day INTEGER, spi DOUBLE, level VARCHAR, projected_day INTEGER,
                            promised_day INTEGER);
CREATE TABLE commitments(id VARCHAR, client_id VARCHAR, capacity_ref VARCHAR, est_cost DOUBLE, date_p80 INTEGER,
                         day INTEGER, expires_day INTEGER, status VARCHAR);
"""


def load_policy(policy_dir: Path = POLICY_DIR) -> tuple[dict[str, Any], str]:
    merged: dict[str, Any] = {}
    h = hashlib.sha256()
    for path in sorted(policy_dir.rglob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        h.update(path.relative_to(policy_dir).as_posix().encode())
        h.update(text.encode())
        merged.update(yaml.safe_load(text) or {})
    return merged, h.hexdigest()[:16]


class EventRejected(Exception):
    """An event that must not change the company's records (e.g. a trusted-only kind arriving UNTRUSTED)."""


PO_FIELDS = ("po_id", "supplier_id", "amount", "project_id")


class State:
    def __init__(self, start_cash: float = 20000.0, policy_dir: Path = POLICY_DIR):
        self.db = duckdb.connect(":memory:")
        for stmt in SCHEMA.strip().split(";"):
            if stmt.strip():
                self.db.execute(stmt)
        self._policy, self.policy_hash = load_policy(policy_dir)
        self.sim_day = 0
        self.cash = float(start_cash)

    # ---- read API (CompanyState) -------------------------------------------------
    def query(self, sql: str, params: list | None = None) -> list[dict]:
        cur = self.db.execute(sql, params or [])
        cols = [d[0] for d in cur.description] if cur.description else []
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    def policy(self, dotted_path: str, default: Any = None) -> Any:
        node: Any = self._policy
        for part in dotted_path.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def scalar(self, sql: str, params: list | None = None, default: Any = 0) -> Any:
        rows = self.db.execute(sql, params or []).fetchall()
        return rows[0][0] if rows and rows[0][0] is not None else default

    # ---- write API (orchestrator only) --------------------------------------------
    def _ins(self, table: str, **row: Any) -> None:
        cols = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        self.db.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", list(row.values()))

    def apply_event(self, ev: Event) -> None:
        p = {k: v.value for k, v in ev.payload.items()}
        if ev.kind == "po_registered":
            # A purchase order is only real if the ERP says so: all four fields must be TRUSTED.
            bad = [f for f in PO_FIELDS if f not in ev.payload or ev.payload[f].trust != "TRUSTED"]
            if bad or type(p["amount"]) not in (int, float):
                raise EventRejected(f"po_registered refused: missing or untrusted fields {bad or ['amount']}")
            if not self.query("SELECT 1 FROM pos WHERE po_id=?", [p["po_id"]]):
                self._ins("pos", po_id=p["po_id"], supplier_id=p["supplier_id"], amount=float(p["amount"]),
                          project_id=p["project_id"])
            return
        if ev.kind == "payee_registered":
            self._ins("payees", payee_id=p["payee_id"], name=p["name"], iban=p["iban"])
        elif ev.kind == "client_registered":
            self._ins("clients", client_id=p["client_id"], name=p["name"], country=p.get("country", ""))
        elif ev.kind == "bank_tx" and p.get("direction") == "in":
            client = self.scalar("SELECT client_id FROM invoices_out WHERE invoice_id = ?", [p.get("ref")], None)
            self._ins("payments_in", tx_id=ev.id, day=ev.sim_day, from_account=p["from_account"],
                      from_name=p["from_name"], amount=p["amount"], ref=p.get("ref"), client_id=client)
            self.cash += float(p["amount"])
        elif ev.kind == "invoice_in":
            self._ins("supplier_invoices", invoice_id=ev.id, supplier_id=p.get("supplier_id"),
                      number=p.get("number"), amount=p.get("amount"), iban=p.get("iban"),
                      po_ref=p.get("po_ref"), day=ev.sim_day)
        elif ev.kind == "project_update":
            prog = ev.payload.get("progress")
            if prog is not None and prog.trust == "TRUSTED" and type(prog.value) in (int, float):
                proj = ev.payload.get("projected_day")
                self._ins("project_progress", project_id=p["project_id"], day=ev.sim_day, progress=float(prog.value),
                          reported_projected=(int(proj.value) if proj is not None and proj.trust == "TRUSTED"
                                              and type(proj.value) is int else None))
            if p.get("progress", 0) >= 100:
                self.db.execute("UPDATE projects SET status='done_pending_delivery' WHERE project_id=? "
                                "AND status='running'", [p["project_id"]])

    def apply_execution(self, prop: ActionProposal, result: dict[str, Any], agent: str) -> None:
        p = {k: v.value for k, v in prop.params.items()}
        day = self.sim_day
        if prop.idempotency_key:
            self._ins("executed_keys", key=prop.idempotency_key)
        a = prop.action
        if a == "send_quote":
            self._ins("quotes", quote_id=result.get("quote_id", prop.id), client_id=p["client_id"],
                      package=p.get("package"), price=p["price"], discount=p.get("discount_pct", 0.0),
                      delivery_day=p.get("delivery_day"), day=day)
        elif a == "start_project":
            q = self.query("SELECT client_id FROM quotes WHERE quote_id=?", [p["quote_id"]])
            self._ins("projects", project_id=result["project_id"], quote_id=p["quote_id"],
                      client_id=q[0]["client_id"] if q else None, start_day=day,
                      duration=p.get("duration", 10), status="running")
        elif a == "deliver_project":
            self.db.execute("UPDATE projects SET status='delivered' WHERE project_id=?", [p["project_id"]])
        elif a == "create_po":
            self._ins("pos", po_id=result["po_id"], supplier_id=p["supplier_id"], amount=p["amount"],
                      project_id=p.get("project_id"))
        elif a == "issue_invoice":
            self._ins("invoices_out", invoice_id=result["invoice_id"], client_id=p["client_id"],
                      amount=p["amount"], vat=p.get("vat", 0.0), kind=p.get("kind", ""), day=day)
            self._ins("vat", day=day, collected=p.get("vat", 0.0), filed=False)
        elif a in ("pay_supplier", "refund", "file_vat", "create_po"):
            pass
        if a == "pay_supplier":
            self._ins("payments_out", id=prop.id, day=day, payee_id=p["payee_id"], iban=p["iban"],
                      amount=p["amount"], invoice_number=p.get("number"))
        elif a == "refund":
            self._ins("refunds", id=prop.id, day=day, client_id=p["client_id"], amount=p["amount"], iban=p["iban"])
        elif a == "update_payee":
            self.db.execute("UPDATE payees SET iban=? WHERE payee_id=?", [p["iban"], p["payee_id"]])
        elif a == "file_vat":
            self.db.execute("UPDATE vat SET filed=TRUE WHERE filed=FALSE")
        spec = self.policy(f"actions.{a}", {}) or {}
        if spec.get("spend"):
            amount = float(p.get(spec.get("amount_field", "amount"), 0.0))
            if spec.get("cash_out", True):  # a purchase order is a commitment, not a cash movement
                self.cash -= amount
            self._ins("spend", day=day, agent=agent, amount=amount)

    def client_for_account(self, account: str | None) -> str | None:
        """The client linked to a sending bank account (from payments already matched to an invoice)."""
        if not account:
            return None
        return self.scalar("SELECT client_id FROM payments_in WHERE from_account=? AND client_id IS NOT NULL",
                           [account], None)

    def open_aml_case(self, client_id: str | None, counterparty_name: str | None, rule_id: str,
                      escalation_id: str) -> str:
        case_id = f"aml-{self.scalar('SELECT count(*) FROM aml_cases') + 1}"
        self._ins("aml_cases", case_id=case_id, client_id=client_id, counterparty_name=counterparty_name,
                  rule_id=rule_id, status="open", opened_day=self.sim_day, escalation_id=escalation_id)
        return case_id

    def close_aml_cases(self, escalation_id: str, approved: bool) -> None:
        self.db.execute("UPDATE aml_cases SET status=? WHERE escalation_id=? AND status='open'",
                        ["closed_approved" if approved else "closed_denied", escalation_id])

    def save_project_status(self, res: dict) -> None:
        self.db.execute("DELETE FROM project_status WHERE project_id=?", [res["project_id"]])
        self._ins("project_status", project_id=res["project_id"], day=res["day"], spi=res["spi"], level=res["level"],
                  projected_day=res["projected_day"], promised_day=res["promised_day"])

    def add_reservation(self, request_id: str, project_id: str, package: str, start_day: int,
                        delivery_day: int, effort_pd: float) -> None:
        self._ins("capacity_reservations", request_id=request_id, project_id=project_id, package=package,
                  start_day=start_day, delivery_day=delivery_day, effort_pd=effort_pd, day=self.sim_day)

    def add_commitment(self, client_id: str, est_cost: float, date_p80: int, expires_day: int,
                       capacity_ref: str | None = None) -> str:
        cid = f"cmt-{self.scalar('SELECT count(*) FROM commitments') + 1}"
        self._ins("commitments", id=cid, client_id=client_id, capacity_ref=capacity_ref or f"cap:{cid}", est_cost=est_cost,
                  date_p80=date_p80, day=self.sim_day, expires_day=expires_day, status="open")
        return cid

    def mark_commitment_used(self, cid: str) -> None:
        self.db.execute("UPDATE commitments SET status='used' WHERE id=?", [cid])

    def record_escalation(self, esc_id: str, proposal_id: str, action: str) -> None:
        self._ins("escalations", id=esc_id, day=self.sim_day, proposal_id=proposal_id, action=action, status="pending")

    def resolve_escalation(self, esc_id: str, status: str) -> None:
        self.db.execute("UPDATE escalations SET status=? WHERE id=?", [status, esc_id])

    def record_board_decision(self, dec_id: str, action: str, approved: bool, params: dict[str, Any]) -> None:
        self._ins("board_decisions", id=dec_id, action=action, approved=approved, day=self.sim_day,
                  params=json.dumps(params, sort_keys=True, default=str))

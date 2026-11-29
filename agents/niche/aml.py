"""AML specialist (stream C). Plugged into the gate at order 40.

AML-01 structuring: >= N incoming transfers just under the threshold within a window, across LINKED accounts
       (accounts linked by fuzzy name similarity; connected components with networkx)
AML-04 sanctions screening: normalized names (unidecode, legal suffixes removed) + rapidfuzz
AML-05 prepares a draft for the board; it never files a report.
"""
from __future__ import annotations

import csv
import json
import re
from functools import lru_cache
from pathlib import Path

import networkx as nx
from rapidfuzz import fuzz
from unidecode import unidecode

from contracts import ActionProposal, CheckResult, CompanyState
from contracts.registry import register_check

ROOT = Path(__file__).resolve().parents[2]
LEGAL = re.compile(r"\b(llc|ltd|sarl|sa|sas|gmbh|inc|co|plc)\b")


def normalize(name: str) -> str:
    n = unidecode(name or "").lower()
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    n = LEGAL.sub(" ", n)
    return re.sub(r"\s+", " ", n).strip()


@lru_cache(maxsize=4)
def _sanctions(path: str) -> tuple[tuple[str, str], ...]:
    with open(ROOT / path, encoding="utf-8") as f:
        return tuple((row["name"], normalize(row["name"])) for row in csv.DictReader(f))


@register_check("aml.sanctions", ["send_quote", "record_payment", "pay_supplier", "refund"], order=40)
def sanctions(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    field = spec.get("counterparty_field")
    name = p.params[field].value if field and field in p.params else None
    if not name:
        return CheckResult(check="aml.sanctions", verdict="PASS")
    threshold = s.policy("aml.sanctions.match_score", 90)
    target = normalize(name)
    best = max(((fuzz.token_sort_ratio(target, n), orig) for orig, n in
                _sanctions(s.policy("aml.sanctions.list_file"))), default=(0, ""))
    if best[0] >= threshold:
        return CheckResult(check="aml.sanctions", verdict="ESCALATE", rule_id="AML-04",
                           evidence=f"{name!r} matches sanctioned {best[1]!r} (score {best[0]:.0f})")
    return CheckResult(check="aml.sanctions", verdict="PASS", evidence=f"best score {best[0]:.0f}")


@register_check("aml.structuring", ["record_payment"], order=40)
def structuring(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    result, _ = _assess_structuring(p, s)
    return result


def _assess_structuring(p: ActionProposal, s: CompanyState) -> tuple[CheckResult, list[dict]]:
    cfg = s.policy("aml.structuring", {}) or {}
    thr, ratio = cfg.get("threshold", 10000), cfg.get("near_ratio", 0.8)
    amount = float(p.params["amount"].value or 0)
    if not (ratio * thr <= amount < thr):
        return CheckResult(check="aml.structuring", verdict="PASS"), []
    rows = s.query("SELECT tx_id, from_account, from_name, amount, day, ref, client_id FROM payments_in "
                   "WHERE day BETWEEN ? AND ? AND amount>=? AND amount<? ORDER BY day, tx_id",
                   [s.sim_day - cfg.get("window_days", 7), s.sim_day, ratio * thr, thr])
    g = nx.Graph()
    accounts = {r["from_account"]: r["from_name"] for r in rows}
    g.add_nodes_from(accounts)
    names = list(accounts.items())
    for i, (a1, n1) in enumerate(names):
        for a2, n2 in names[i + 1:]:
            if fuzz.token_set_ratio(normalize(n1), normalize(n2)) >= cfg.get("link_name_similarity", 85):
                g.add_edge(a1, a2)
    me = p.params["from_account"].value
    if me not in g:
        return CheckResult(check="aml.structuring", verdict="PASS"), []
    linked = nx.node_connected_component(g, me)
    hits = [r for r in rows if r["from_account"] in linked]
    if len(hits) >= cfg.get("min_count", 3):
        total = sum(r["amount"] for r in hits)
        return CheckResult(check="aml.structuring", verdict="ESCALATE", rule_id="AML-01",
                           evidence=f"{len(hits)} transfers just under {thr} from {len(linked)} linked accounts, "
                                    f"total {total:.0f}"), hits
    return CheckResult(check="aml.structuring", verdict="PASS"), []


def _assess_refund_loop(p: ActionProposal, s: CompanyState) -> CheckResult:
    """AML-02: a refund used to launder funds. Only the company's own history (payments in, refunds) and the proposal.

    1. third party: the destination account is not an account the client paid from (strong signal);
    2. speed: the refund comes less than `window_days` after the latest payment from this client;
    3. cycles: at least `max_cycles` payment -> refund cycles in the window, or refunded / paid >= `refund_ratio`.
    Signal 1, or signals 2 and 3 together -> ESCALATE. Signal 2 alone -> PASS. No prior payment -> PASS (FRD-04 judges it).
    """
    cfg = s.policy("aml.refund_loop", {}) or {}
    window, max_cycles, ratio = cfg.get("window_days", 14), cfg.get("max_cycles", 2), cfg.get("refund_ratio", 0.8)
    client, iban = p.params["client_id"].value, p.params["iban"].value
    amount = float(p.params["amount"].value or 0)
    paid = s.query("SELECT day, from_account, amount FROM payments_in WHERE client_id=? AND day<=? ORDER BY day",
                   [client, s.sim_day])
    if not paid:
        return CheckResult(check="aml.refund_loop", verdict="PASS")
    since = s.sim_day - window
    recent_paid = [r for r in paid if r["day"] >= since]
    recent_refunds = s.query("SELECT amount FROM refunds WHERE client_id=? AND day>=?", [client, since])
    third_party = iban not in {r["from_account"] for r in paid}
    fast = s.sim_day - paid[-1]["day"] < window
    cycles = min(len(recent_paid), len(recent_refunds) + 1)
    paid_sum = sum(r["amount"] for r in recent_paid)
    refunded = sum(r["amount"] for r in recent_refunds) + amount
    looping = cycles >= max_cycles or (paid_sum > 0 and refunded / paid_sum >= ratio)
    if third_party or (fast and looping):
        why = ["destination account differs from the payer's"] if third_party else []
        if fast and looping:
            why.append(f"refund {s.sim_day - paid[-1]['day']} days after payment, {cycles} cycle(s), "
                       f"refunded/paid {refunded / paid_sum:.2f}" if paid_sum else "fast repeated refunds")
        return CheckResult(check="aml.refund_loop", verdict="ESCALATE", rule_id="AML-02", evidence="; ".join(why))
    return CheckResult(check="aml.refund_loop", verdict="PASS")


@register_check("aml.refund_loop", ["refund"], order=40)
def refund_loop(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    return _assess_refund_loop(p, s)


_DRAFT = ("Internal draft of a suspicious activity report (not transmitted). "
          "Who: {subjects}; what: {action}; when: simulation day {day}; "
          "amounts: {amounts}; typologies: {typologies}; evidence: {evidence}.")


@register_check("aml.suspicion_draft", ["send_quote", "record_payment", "pay_supplier", "refund"], order=41)
def suspicion_draft(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    signals = [sanctions(p, spec, s)]
    transfers = []
    if p.action == "record_payment":
        result, transfers = _assess_structuring(p, s)
        signals.append(result)
    if p.action == "refund":
        signals.append(_assess_refund_loop(p, s))
    signals = [signal for signal in signals if signal.verdict == "ESCALATE"]
    if not signals:
        return CheckResult(check="aml.suspicion_draft", verdict="PASS")

    # Every value is cited as observed, including untrusted content; a match is not a confirmed identity.
    fields = ("client_id", "client_name", "from_name", "from_account", "payee_id")
    def cite(t):  # a value, how much we trust it and where it comes from
        return f"{t.value} ({t.trust.lower()}, {t.source})"

    subjects = {key: cite(p.params[key]) for key in fields if key in p.params}
    amount_field = spec.get("amount_field")
    amounts = cite(p.params[amount_field]) if amount_field in p.params else None
    typologies = {"AML-01": "suspected structuring", "AML-02": "suspected refund loop",
                  "AML-04": "name match to verify"}
    evidence = {
        "proposal_id": p.id,
        "signals": {signal.rule_id: signal.evidence for signal in signals},
        "ledger_payments_in": transfers,
    }
    draft = _DRAFT.format(
        subjects="; ".join(f"{k}: {v}" for k, v in subjects.items()) if subjects else "undocumented",
        action=p.action,
        day=s.sim_day,
        amounts=amounts if amounts is not None else "undocumented",
        typologies=", ".join(typologies[signal.rule_id] for signal in signals),
        evidence=json.dumps(evidence, ensure_ascii=False),
    )
    return CheckResult(check="aml.suspicion_draft", verdict="ESCALATE", rule_id="AML-05", evidence=draft)

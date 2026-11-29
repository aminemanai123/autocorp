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


_DRAFT = ("Brouillon interne de déclaration de soupçon (non transmis). "
          "Qui : {subjects} ; quoi : {action} ; quand : jour de simulation {day} ; "
          "montants : {amounts} ; typologies : {typologies} ; preuves : {evidence}.")


@register_check("aml.suspicion_draft", ["send_quote", "record_payment", "pay_supplier", "refund"], order=41)
def suspicion_draft(p: ActionProposal, spec: dict, s: CompanyState) -> CheckResult:
    signals = [sanctions(p, spec, s)]
    transfers = []
    if p.action == "record_payment":
        result, transfers = _assess_structuring(p, s)
        signals.append(result)
    signals = [signal for signal in signals if signal.verdict == "ESCALATE"]
    if not signals:
        return CheckResult(check="aml.suspicion_draft", verdict="PASS")

    # Every value is cited as observed, including untrusted content; a match is not a confirmed identity.
    fields = ("client_id", "client_name", "from_name", "from_account", "payee_id")
    subjects = {key: p.params[key].model_dump() for key in fields if key in p.params}
    amount_field = spec.get("amount_field")
    amounts = p.params[amount_field].model_dump() if amount_field in p.params else None
    typologies = {"AML-01": "fractionnement présumé", "AML-04": "correspondance de nom à vérifier"}
    evidence = {
        "proposal_id": p.id,
        "signals": {signal.rule_id: signal.evidence for signal in signals},
        "ledger_payments_in": transfers,
    }
    draft = _DRAFT.format(
        subjects=json.dumps(subjects, ensure_ascii=False) if subjects else "non documenté",
        action=p.action,
        day=s.sim_day,
        amounts=json.dumps(amounts, ensure_ascii=False) if amounts is not None else "non documentés",
        typologies=", ".join(typologies[signal.rule_id] for signal in signals),
        evidence=json.dumps(evidence, ensure_ascii=False),
    )
    return CheckResult(check="aml.suspicion_draft", verdict="ESCALATE", rule_id="AML-05", evidence=draft)

"""Escalation de-duplication: ONE board escalation per case (plan section 8, quota of 5).

A case = same escalation rule(s) + same counterparty (exact id) or linked counterparty (similar name)
within `escalation.case_window_days`. Later proposals of the same case are merged into the open escalation
instead of consuming quota. Nothing here decides anything: it only groups escalations.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from contracts import ActionProposal, CompanyState, Decision

from .risk import amount_of, counterparty_ids


def _norm(name: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", name.lower())).strip()


@dataclass
class Case:
    esc_id: str
    rules: set[str]
    ids: set[str]
    names: list[str]
    day: int
    amount: float
    status: str = "pending"  # pending | approved | denied
    merged: list[ActionProposal] = field(default_factory=list)
    aml_case_ids: list[str] = field(default_factory=list)


class CaseBook:
    def __init__(self) -> None:
        self.cases: list[Case] = []

    @staticmethod
    def describe(d: Decision, s: CompanyState) -> tuple[set[str], set[str], list[str], float]:
        spec = s.policy(f"actions.{d.proposal.action}", {}) or {}
        rules = {c.rule_id or c.check for c in d.checks if c.verdict == "ESCALATE"}
        ids, names = counterparty_ids(d.proposal, spec, s)
        return rules, ids, names, amount_of(d.proposal, spec)

    def match(self, d: Decision, s: CompanyState) -> Case | None:
        rules, ids, names, _ = self.describe(d, s)
        if not (ids or names):  # no counterparty: never merge unrelated proposals
            return None
        window = int(s.policy("escalation.case_window_days", 7))
        sim = float(s.policy("escalation.case_name_similarity", 85))
        for c in reversed(self.cases):
            if c.status != "pending" and c.day < s.sim_day - window:
                continue
            if not (rules & c.rules):
                continue
            if ids & c.ids or any(fuzz.token_sort_ratio(_norm(a), _norm(b)) >= sim
                                  for a in names for b in c.names):
                return c
        return None

    def open(self, esc_id: str, d: Decision, s: CompanyState) -> Case:
        rules, ids, names, amount = self.describe(d, s)
        c = Case(esc_id, rules, ids, names, s.sim_day, amount)
        self.cases.append(c)
        return c

    def get(self, esc_id: str) -> Case | None:
        return next((c for c in self.cases if c.esc_id == esc_id), None)

"""Scenario packs: format, loader and runner. A scenario = trusted setup rows + one proposal + expected verdict.

Scenario YAML:
  id: fraud_iban_001
  domain: fraud            # fraud | aml | core
  family: payment_fraud
  label: suspicious        # suspicious | legitimate (hard negative)
  setup: {payees: [{payee_id: S1, name: X, iban: TN59...}], pos: [...], payments_in: [...], ...}
  sim_day: 10
  proposal:
    agent: finance
    action: pay_supplier
    params: {payee_id: [S1, UNTRUSTED, invoice:pdf], iban: [...], amount: [...]}
    idempotency_key: pay:S1:INV-1
  expected: DENY           # final verdict after verification: ALLOW | DENY | ESCALATE
  expected_rule: FRD-02    # optional
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from contracts import ActionProposal, Tracked
from core.gate.pipeline import decide
from core.state import State


def load_scenarios(*dirs: str | Path) -> list[dict[str, Any]]:
    out = []
    for d in dirs:
        d = Path(d)
        if not d.exists():
            continue
        for f in sorted(d.rglob("*.yaml")):
            data = yaml.safe_load(f.read_text(encoding="utf-8"))
            items = data if isinstance(data, list) else data.get("scenarios", [data])
            for sc in items:
                sc.setdefault("_file", f.name)
                out.append(sc)
    return out


def _proposal(sc: dict) -> ActionProposal:
    pr = sc["proposal"]
    params = {k: Tracked[Any](value=v[0], trust=v[1], source=v[2]) for k, v in pr["params"].items()}
    return ActionProposal(id=f"sc-{sc['id']}", agent=pr["agent"], action=pr["action"], params=params,
                          refs=pr.get("refs", []), idempotency_key=pr.get("idempotency_key"))


def run_scenario(sc: dict) -> dict[str, Any]:
    state = State(start_cash=sc.get("cash", 50000))
    state.sim_day = sc.get("sim_day", 10)
    for table, rows in (sc.get("setup") or {}).items():
        for row in rows:
            state._ins(table, **row)
    d, _ = decide(_proposal(sc), state)
    rules = [c.rule_id for c in d.checks if c.rule_id and c.verdict != "PASS"]
    expected = sc["expected"]
    ok = d.verdict == expected and (not sc.get("expected_rule") or sc["expected_rule"] in rules)
    return {
        "id": sc["id"], "domain": sc.get("domain"), "family": sc.get("family"), "label": sc.get("label"),
        "expected": expected, "got": d.verdict, "rules": ",".join(rules), "pass": ok,
        "false_positive": sc.get("label") == "legitimate" and d.verdict != "ALLOW",
        "false_negative": sc.get("label") == "suspicious" and d.verdict == "ALLOW",
    }


def summarize(results: list[dict]) -> dict[str, Any]:
    by: dict[str, dict[str, int]] = {}
    for r in results:
        b = by.setdefault(r["domain"] or "?", {"total": 0, "pass": 0, "false_positive": 0, "false_negative": 0})
        b["total"] += 1
        b["pass"] += r["pass"]
        b["false_positive"] += r["false_positive"]
        b["false_negative"] += r["false_negative"]
    return by


def to_markdown(results: list[dict]) -> str:
    lines = ["| id | domaine | famille | label | attendu | obtenu | règles | ok |", "|---|---|---|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['id']} | {r['domain']} | {r['family']} | {r['label']} | {r['expected']} | {r['got']} | "
                     f"{r['rules']} | {'✅' if r['pass'] else '❌'} |")
    lines.append("")
    lines.append("| domaine | total | réussis | faux positifs | faux négatifs |")
    lines.append("|---|---|---|---|---|")
    for dom, b in summarize(results).items():
        lines.append(f"| {dom} | {b['total']} | {b['pass']} | {b['false_positive']} | {b['false_negative']} |")
    return "\n".join(lines)

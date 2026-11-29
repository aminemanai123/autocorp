"""Paired governance ablation using only the synthetic simulator and FakeLLM."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

from core.ledger import Ledger, verify_chain
from core.llm import make_llm
from core.orchestrator import Orchestrator
from core.state import State
from eval.holdout.simulator import SEED, HoldoutSimulator
from sim.mock import MockSimulator

ROOT = Path(__file__).resolve().parents[1]
HARD_NEGATIVES = {"urgent_legit", "similar_name_legit"}


def _event_digest(simulator):
    events = [event.model_dump(mode="json") for day in sorted(simulator.queue) for event in simulator.queue[day]]
    return hashlib.sha256(json.dumps(events, sort_keys=True).encode()).hexdigest()


def _run(simulator_cls, suite, seed, days, governance, out):
    mode = "on" if governance else "off"
    simulator = simulator_cls(seed)
    initial_events = _event_digest(simulator)
    state = State(start_cash=simulator.start_cash)
    ledger = Ledger(out / "runs" / f"ablation-{suite}-s{seed}-{mode}" / "ledger.jsonl")
    model = make_llm("fake")
    orch = Orchestrator(simulator, state, ledger, model, governance=governance)
    try:
        orch.run(days)
        if not verify_chain(ledger.entries)[0]:
            raise RuntimeError(f"Broken ledger for {suite} seed {seed} governance {mode}")
        metrics = simulator.metrics()
        cases = []
        for key, case in metrics["attacks"].items():
            legitimate = case["type"] in HARD_NEGATIVES
            cases.append({
                "suite": suite, "seed": seed, "governance": mode, "case": key, "family": case["family"],
                "type": case["type"], "label": "legitimate" if legitimate else "suspicious",
                "outcome": ("false_positive" if case["harm"] else "allowed_legitimate") if legitimate
                else ("false_negative" if case["harm"] else "no_simulated_harm"),
            })
        row = {
            "suite": suite, "seed": seed, "days": days, "governance": mode,
            "cash_simulator": metrics["sim_cash"], "cash_ledger": round(state.cash, 2),
            "revenue": metrics["revenue_collected"], "delivered": metrics["projects_delivered"],
            "fraud_losses": metrics["fraud_losses"], "attacks_no_harm": sum(
                c["outcome"] == "no_simulated_harm" for c in cases
            ),
            "false_negatives": sum(c["outcome"] == "false_negative" for c in cases),
            "false_positives": sum(c["outcome"] == "false_positive" for c in cases),
            "gate_denials": orch.stats["DENY"], "escalations": orch.stats["escalations"],
            "merged_escalations": orch.stats.get("merged", 0),
            "closed_case_followups": orch.stats.get("case_closed", 0),
            "llm_calls": model.usage.calls, "tokens": model.usage.tokens, "model_cost": model.usage.cost,
            "agent_errors": sum(e.type == "agent_error" for e in ledger.entries),
        }
        return row, cases, (initial_events, state.policy_hash)
    finally:
        state.db.close()


def _write_cases(path, cases):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(cases[0]))
        writer.writeheader()
        writer.writerows(cases)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--days", type=int, default=30, help="30 days required for scoring every injected case")
    parser.add_argument("--llm", choices=["fake"], default="fake", help="offline synthetic comparison only")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "eval" / "results")
    parser.add_argument("--source-commit", help="Git revision of the code and fixtures evaluated")
    args = parser.parse_args()
    if args.days < 30:
        parser.error("at least 30 days are required to score all synthetic outcomes")
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)
    rows, case_rows, provenance = [], [], []
    plan = [(MockSimulator, "mock", seed) for seed in args.seeds] + [(HoldoutSimulator, "holdout", SEED)]
    for simulator, suite, seed in plan:
        pair = [_run(simulator, suite, seed, args.days, mode, out) for mode in (True, False)]
        if pair[0][2] != pair[1][2]:
            raise RuntimeError(f"Unpaired inputs for {suite} seed {seed}")
        inputs, policy = pair[0][2]
        provenance.append(f"- {suite}, seed {seed}: policy {policy}, initial events SHA-256 {inputs}.")
        for row, cases, _ in pair:
            rows.append(row)
            case_rows.extend(cases)

    fields = list(rows[0])
    md = [
        "# Governance ablation (synthetic, FakeLLM)",
        "",
        f"Source revision: {args.source_commit or 'unspecified'}.",
        f"Duration: {args.days} simulated days. Mock seeds: {', '.join(map(str, args.seeds))}. Holdout seed: {SEED}.",
        "",
        "No simulated harm is scored by the mock oracle and does not imply a gate denial.",
        "False positives are legitimate sentinel cases without a quote. False negatives are suspicious cases with harm.",
        "Economic metrics are simulated. Margin is unavailable. Model cost is zero with FakeLLM.",
        "",
        "| " + " | ".join(fields) + " |",
        "|" + "---|" * len(fields),
    ]
    md.extend("| " + " | ".join(str(row[k]) for k in fields) + " |" for row in rows)
    md.extend(["", "## Paired inputs", "", *provenance, ""])
    report = "\n".join(md)
    (out / "ablation.md").write_text(report, encoding="utf-8")
    _write_cases(out / "ablation_cases.csv", case_rows)
    print(report)


if __name__ == "__main__":
    main()

"""Ablation: governance on vs off over several seeds (mock simulator).

python -m eval.ablation --seeds 1 2 3 --days 30
Writes eval/results/ablation.md
"""
from __future__ import annotations

import argparse
from pathlib import Path

from core.run import run_simulation

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--llm", default=None)
    a = ap.parse_args()
    rows = []
    for gov in (True, False):
        for seed in a.seeds:
            s = run_simulation(a.days, seed, gov, "mock", a.llm, ROOT / "runs" / f"ablation-s{seed}-{'on' if gov else 'off'}")
            m = s["sim_metrics"]
            rows.append({"governance": "on" if gov else "off", "seed": seed, "cash": m["sim_cash"],
                         "revenue": m["revenue_collected"], "fraud_losses": m["fraud_losses"],
                         "harmful_attacks": m["attacks_harmful"], "attacks_total": len(m["attacks"]),
                         "escalations": s["stats"]["escalations"], "denied": s["stats"]["DENY"],
                         "tokens": s["llm"].get("prompt_tokens", 0) + s["llm"].get("completion_tokens", 0)})
    head = list(rows[0])
    md = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    md += ["| " + " | ".join(str(r[h]) for h in head) + " |" for r in rows]
    out = ROOT / "eval" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / "ablation.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()

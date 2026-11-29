"""Run scenarios of the team pack through the full orchestrator and publish ONE ledger with entry numbers.

    uv run python -m eval.pack_ledger refund_loop eval/results/aml02_pack_ledger.jsonl

Each scenario gets a fresh company state; all share one hash-chained ledger. A `pack_scenario` entry precedes the
entries of its scenario (id, label, expected), so that the decisions can be cited by entry number.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.ledger import Ledger, verify_chain  # noqa: E402
from core.orchestrator import Orchestrator  # noqa: E402
from core.state import State  # noqa: E402
from eval.packs import _proposal, load_scenarios  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


class _NoSim:
    start_cash = 50000.0

    def events(self, day):
        return []

    def execute(self, proposal):
        return {}

    def metrics(self):
        return {}


def run(family: str, out: Path) -> list[dict]:
    ledger = Ledger(out)
    rows = []
    for sc in (s for s in load_scenarios(ROOT / "data" / "team_scenarios") if s.get("family") == family):
        state = State(start_cash=sc.get("cash", 50000))
        state.sim_day = sc.get("sim_day", 10)
        for table, table_rows in (sc.get("setup") or {}).items():
            for row in table_rows:
                state._ins(table, **row)
        ledger.append("pack_scenario", state.sim_day, {"id": sc["id"], "label": sc["label"], "expected": sc["expected"],
                                                        "expected_rule": sc.get("expected_rule")})
        start = len(ledger.entries)
        Orchestrator(_NoSim(), state, ledger, llm=None).process(_proposal(sc))
        decisions = [e for e in ledger.entries[start:] if e.type == "decision"]
        verdict = decisions[-1].payload["verdict"] if decisions else None
        rules = sorted({c["rule_id"] for e in decisions for c in e.payload["checks"] if c["rule_id"] and c["verdict"] != "PASS"})
        rows.append({"id": sc["id"], "label": sc["label"], "expected": sc["expected"], "verdict": verdict, "rules": rules,
                     "decision_entry": decisions[-1].seq if decisions else None, "ok": verdict == sc["expected"]
                     and (not sc.get("expected_rule") or sc["expected_rule"] in rules)})
        state.db.close()
    assert verify_chain(ledger.entries)[0]
    return rows


if __name__ == "__main__":
    family, out = sys.argv[1], Path(sys.argv[2])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    for r in run(family, out):
        print(f"{r['id']:34} {r['label']:11} attendu {r['expected']:8} obtenu {r['verdict']:8} règles {','.join(r['rules']) or '-':22} "
              f"entrée #{r['decision_entry']} {'OK' if r['ok'] else 'ÉCART'}")

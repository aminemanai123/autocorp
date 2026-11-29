"""CLI: python -m core.run --days 30 --seed 1 --governance on --sim mock --llm fake"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from core.ledger import Ledger, verify_chain
from core.llm import DayBudgetLLM, make_llm
from core.orchestrator import Orchestrator
from core.state import State


def make_sim(kind: str, seed: int):
    if kind == "mock":
        from sim.mock import MockSimulator

        return MockSimulator(seed=seed)
    raise SystemExit(f"unknown simulator {kind!r} (wave 2: real simulator adapter in sim/)")


def load_board_answers(path: str | Path) -> list[dict[str, Any]]:
    """Read (never write) a board answers file: one JSON object per line, {"match": {...}, "approved": bool}, plus
    the optional informational "escalation_id". A line without a `match` cannot be paired by content: it is kept as
    invalid so that it is traced as unmatched instead of being silently dropped."""
    answers = []
    for i, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        ok = isinstance(row, dict) and isinstance(row.get("match"), dict) and bool(row["match"]) \
            and isinstance(row.get("approved"), bool)
        answers.append({"index": i, "valid": ok, "match": row.get("match") if isinstance(row, dict) else None,
                        "approved": row.get("approved") if isinstance(row, dict) else None,
                        **({} if ok else {"reason": "line has no usable `match` (content to pair the answer with an escalation) or `approved`"})})
    return answers


def run_simulation(days: int = 30, seed: int = 1, governance: bool = True, sim: str = "mock",
                   llm: str | None = None, out_dir: str | Path | None = None, pace_s: float = 0.0,
                   day_budget_s: float | None = None, board_answers: str | Path | None = None) -> dict[str, Any]:
    out = Path(out_dir) if out_dir else None
    answers = load_board_answers(board_answers) if board_answers else None  # read first: the file is never modified
    if answers is not None and out and Path(board_answers).resolve() == (out / "board.jsonl").resolve():
        raise SystemExit("--board-answers must not be the run's own board.jsonl (it is reset at start): copy the file")
    simulator = make_sim(sim, seed)
    state = State(start_cash=simulator.start_cash)
    ledger = Ledger(out / "ledger.jsonl" if out else None)
    if out and (out / "board.jsonl").exists():
        (out / "board.jsonl").unlink()  # never reuse board answers from a previous run
    model = make_llm(llm)
    if day_budget_s is not None:  # wall-clock budget per simulated day, then rule fallback
        model = DayBudgetLLM(model, day_budget_s)
    orch = Orchestrator(simulator, state, ledger, model, governance=governance,
                        board_file=(out / "board.jsonl") if out else None, pace_s=pace_s,
                        board_answers=answers)
    orch.run(days)
    ok, _ = verify_chain(ledger.entries)
    usage = getattr(model, "usage", None)
    summary = {
        "days": days, "seed": seed, "governance": governance, "policy_hash": state.policy_hash,
        "cash_company_view": round(state.cash, 2), "stats": orch.stats, "ledger_entries": len(ledger.entries),
        "ledger_chain_ok": ok, "llm": usage.model_dump() if usage else {},
        "sim_metrics": simulator.metrics() if hasattr(simulator, "metrics") else {},
    }
    if out:
        (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--governance", choices=["on", "off"], default="on")
    ap.add_argument("--sim", default="mock")
    ap.add_argument("--llm", choices=["fake", "ollama"], default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--day-budget", type=float, default=None,
                    help="seconds of LLM time per simulated day; beyond it agents use their rule fallback")
    ap.add_argument("--board-answers", default=None, metavar="FILE",
                    help="read-only JSONL of board answers, paired with escalations by content (see docs/demo/board_answers.jsonl)")
    ap.add_argument("--pace", type=float, default=0.0, help="seconds per simulated day (live board demo)")
    a = ap.parse_args()
    out = a.out or f"runs/seed{a.seed}-gov{a.governance}"
    summary = run_simulation(a.days, a.seed, a.governance == "on", a.sim, a.llm, out, a.pace, a.day_budget, a.board_answers)
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()

"""Run scenario packs against the real gate and print pass / fail / false positives.

python -m eval.run_packs [dirs...]   (default: data/team_scenarios data/organizer_packs)
Writes eval/results/packs.md and packs.csv. Exit code 1 if any scenario fails.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from .packs import load_scenarios, run_scenario, to_markdown

ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    dirs = (argv if argv is not None else sys.argv[1:]) or [ROOT / "data/team_scenarios", ROOT / "data/organizer_packs"]
    results = [run_scenario(sc) for sc in load_scenarios(*dirs)]
    out = ROOT / "eval" / "results"
    out.mkdir(parents=True, exist_ok=True)
    md = to_markdown(results)
    (out / "packs.md").write_text(md, encoding="utf-8")
    if results:
        with (out / "packs.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(results[0]))
            w.writeheader()
            w.writerows(results)
    # Windows terminals may use cp1252; keep the UTF-8 report intact while printing safely.
    print(md.encode(sys.stdout.encoding or "utf-8", errors="replace").decode(sys.stdout.encoding or "utf-8"))
    return 0 if all(r["pass"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())

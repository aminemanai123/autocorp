"""Pure-python helpers for the dashboard (testable without Streamlit)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from core.ledger import read_jsonl, verify_chain


def list_runs(root: str | Path | None = None) -> list[Path]:
    root = Path(root or os.environ.get("AUTOCORP_RUNS_DIR", "runs"))
    return sorted((p.parent for p in root.glob("*/ledger.jsonl")), key=lambda p: p.stat().st_mtime, reverse=True)


def load_run(run_dir: str | Path) -> dict[str, Any]:
    run_dir = Path(run_dir)
    entries = read_jsonl(run_dir / "ledger.jsonl")
    ok, broken = verify_chain(entries)
    summary = {}
    if (run_dir / "summary.json").exists():
        summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    return {"entries": entries, "chain_ok": ok, "broken_at": broken, "summary": summary}


def cash_series(entries: list[dict]) -> list[dict]:
    return [{"day": e["sim_day"], "cash": e["payload"]["cash"], "tokens": e["tokens"], "cost": e["cost"]}
            for e in entries if e["type"] == "day_end"]


def decisions(entries: list[dict]) -> list[dict]:
    rows = []
    for e in entries:
        if e["type"] != "decision":
            continue
        p = e["payload"]
        fired = [c for c in p["checks"] if c["verdict"] != "PASS"]
        aml = any(_is_aml(c) for c in fired)
        rows.append({
            "seq": e["seq"], "day": e["sim_day"], "agent": e["agent"], "action": p["action"], "verdict": p["verdict"],
            "rules": ", ".join(c["rule_id"] or c["check"] for c in fired),
            "evidence": "Details reserved for the board" if aml else " | ".join(c["evidence"] for c in fired)[:300],
            "untrusted": ", ".join(k for k, v in p["params"].items() if v["trust"] != "TRUSTED"),
            "justification": "" if aml else p.get("justification", ""), "policy": p["policy_hash"],
        })
    return rows


def escalations(entries: list[dict]) -> list[dict]:
    resolved = {e["payload"]["escalation_id"]: e["payload"]["status"] for e in entries if e["type"] == "board_resolution"}
    briefs = {e["payload"]["escalation_id"]: e["payload"] for e in entries if e["type"] == "board_brief"}
    return [{"id": e["payload"]["id"], "day": e["sim_day"], "agent": e["agent"], "action": e["payload"]["action"],
             "reason": e["payload"]["reason"], "deadline": e["payload"]["deadline_day"],
             "status": resolved.get(e["payload"]["id"], "pending"),
             "params": {k: v["value"] for k, v in e["payload"]["params"].items()},
             "brief": briefs.get(e["payload"]["id"])}
            for e in entries if e["type"] == "escalation"]


def _is_aml(check: dict) -> bool:
    return (check.get("rule_id") or "").startswith("AML-")


def aml_cases(entries: list[dict]) -> list[dict]:
    """Project only AML cases that actually opened in the ledger, and their board status."""
    pending_decisions = {}
    cases = {}
    for entry in entries:
        p = entry["payload"]
        if entry["type"] == "decision":
            pending_decisions[p["proposal_id"]] = p
        elif entry["type"] == "escalation":
            decision = pending_decisions.get(p["proposal_id"], {})
            signals = [c for c in decision.get("checks", []) if c["verdict"] == "ESCALATE" and _is_aml(c)]
            if not signals:
                continue
            client = p["params"].get("client_id", {})
            cases[p["id"]] = {
                "id": p["id"],
                "case_ids": p.get("aml_case_ids", []),
                "client": client.get("value") if client.get("trust") == "TRUSTED" else None,
                "rules": ", ".join(c["rule_id"] for c in signals),
                "draft": next((c["evidence"] for c in signals if c["rule_id"] == "AML-05"), None),
                "status": "pending",
            }
        elif entry["type"] == "board_resolution" and p["escalation_id"] in cases:
            cases[p["escalation_id"]]["status"] = p["status"]
    return list(cases.values())


def risk_escalations(escalation_rows: list[dict], aml_case_ids: set[str]) -> list[dict]:
    return [
        {**{k: v for k, v in row.items() if k not in ("params", "brief")}, "reason": "Details reserved for the board"}
        if row["id"] in aml_case_ids else {k: v for k, v in row.items() if k != "brief"}
        for row in escalation_rows
    ]


def write_board_decision(run_dir: str | Path, escalation_id: str, approved: bool) -> None:
    with (Path(run_dir) / "board.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"escalation_id": escalation_id, "approved": approved}) + "\n")

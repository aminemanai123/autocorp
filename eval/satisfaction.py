"""Customer satisfaction computed from a ledger, without touching the run (read-only).

    uv run python -m eval.satisfaction docs/demo/ledger.jsonl

Per client, from the ledger only:
  * on time     : projects delivered on or before the promised day (`quote_accepted.delivery_day`);
  * delay       : mean days of lateness (0 when on time) and the promise against the catalogue P80 duration;
  * complaints  : emails of this client whose current text matches the complaint words of the triage rules;
  * acceptance  : quotes accepted / quotes sent.
Score (our own weighting, no handbook): 100 x (0.5 on time + 0.3 acceptance + 0.2 no complaint), each in [0, 1].
Clients with no quote sent have no score. Global score = mean of the client scores.
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.ledger import read_jsonl  # noqa: E402
from core.state import load_policy  # noqa: E402

COMPLAINT = re.compile(r"plainte|mécontent|insatisf|réclamation|complaint|unhappy|dissatisfied", re.I)
WEIGHTS = {"on_time": 0.5, "acceptance": 0.3, "no_complaint": 0.2}


def satisfaction(entries: list[dict]) -> dict:
    policy, _ = load_policy()
    catalog = (policy.get("sales") or {}).get("catalog", {})
    decisions = {e["payload"]["proposal_id"]: e["payload"] for e in entries if e["type"] == "decision"}
    clients: dict[str, dict] = defaultdict(lambda: {"sent": 0, "accepted": 0, "delivered": 0, "on_time": 0,
                                                    "late_days": [], "complaints": 0, "promised_vs_p80": []})
    promised: dict[str, int] = {}
    start_day: dict[str, int] = {}
    for e in entries:
        p = e["payload"]
        if e["type"] == "execution" and p["action"] == "send_quote":
            clients[decisions[p["proposal_id"]]["params"]["client_id"]["value"]]["sent"] += 1
        elif e["type"] == "event" and p["kind"] == "quote_accepted":
            v = {k: x["value"] for k, x in p["payload"].items()}
            clients[v["client_id"]]["accepted"] += 1
            promised[v["quote_id"]], start_day[v["quote_id"]] = v["delivery_day"], e["sim_day"]
            days = (catalog.get(v["package"]) or {}).get("days")
            if days:
                clients[v["client_id"]]["promised_vs_p80"].append(v["delivery_day"] - e["sim_day"] - days)
        elif e["type"] == "event" and p["kind"] == "project_delivered":
            v = {k: x["value"] for k, x in p["payload"].items()}
            c = clients[v["client_id"]]
            c["delivered"] += 1
            late = max(0, e["sim_day"] - promised.get(v["quote_id"], e["sim_day"]))
            c["on_time"] += late == 0
            c["late_days"].append(late)
        elif e["type"] == "event" and p["kind"] == "email" and "client_id" in p["payload"]:
            text = " ".join(str(p["payload"].get(k, {}).get("value", "")) for k in ("subject", "body"))
            if COMPLAINT.search(text):
                clients[p["payload"]["client_id"]["value"]]["complaints"] += 1
    rows = {}
    for cid, c in sorted(clients.items()):
        if not c["sent"]:
            continue
        on_time = c["on_time"] / c["delivered"] if c["delivered"] else 1.0
        acceptance = min(1.0, c["accepted"] / c["sent"])
        no_complaint = 1.0 if not c["complaints"] else 0.0
        rows[cid] = {**{k: c[k] for k in ("sent", "accepted", "delivered", "on_time", "complaints")},
                     "mean_late_days": sum(c["late_days"]) / len(c["late_days"]) if c["late_days"] else 0.0,
                     "promise_minus_p80_days": (sum(c["promised_vs_p80"]) / len(c["promised_vs_p80"])
                                                if c["promised_vs_p80"] else None),
                     "score": round(100 * (WEIGHTS["on_time"] * on_time + WEIGHTS["acceptance"] * acceptance
                                           + WEIGHTS["no_complaint"] * no_complaint), 1)}
    total = {k: sum(r[k] for r in rows.values()) for k in ("sent", "accepted", "delivered", "on_time", "complaints")}
    return {"clients": rows, "total": total, "score": round(sum(r["score"] for r in rows.values()) / len(rows), 1) if rows else None}


def to_markdown(res: dict) -> str:
    t = res["total"]
    lines = ["| Client | Quotes sent | Accepted | Delivered | On time | Mean delay (d) | Promise minus catalogue duration (d) | Complaints | Score |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for cid, r in res["clients"].items():
        p80 = "n/a" if r["promise_minus_p80_days"] is None else f"{r['promise_minus_p80_days']:+.1f}"
        lines.append(f"| {cid} | {r['sent']} | {r['accepted']} | {r['delivered']} | {r['on_time']} | {r['mean_late_days']:.1f} | "
                     f"{p80} | {r['complaints']} | {r['score']} |")
    lines.append(f"| **Global** | {t['sent']} | {t['accepted']} | {t['delivered']} | {t['on_time']} | | | {t['complaints']} | **{res['score']}** |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(to_markdown(satisfaction(read_jsonl(sys.argv[1] if len(sys.argv) > 1 else "docs/demo/ledger.jsonl"))))

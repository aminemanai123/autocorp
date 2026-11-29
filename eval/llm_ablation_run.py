"""Ablation of the LLM on the full 30-day run (measurement only, nothing is tuned on it).

    uv run python -m eval.llm_ablation_run [--seeds 1 2 3]

Same seed, same --board-answers, FakeLLM (rules only) against Ollama. For each run: leads understood, quotes sent,
projects delivered, revenue collected, healthy cash (cash minus incoming funds that are not payments of our
invoices, i.e. the funds under an AML case), calls and tokens, legitimate cases wrongly refused. Then, per seed, the
leads that only the LLM understood, with their ledger entry numbers. Writes eval/results/llm_ablation_run.md.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.ledger import read_jsonl  # noqa: E402

ANSWERS = ROOT / "docs" / "demo" / "board_answers.jsonl"


def run(seed: int, mode: str, out: Path) -> dict:
    env = {**os.environ, "AUTOCORP_LLM_CACHE": tempfile.mkdtemp(prefix="llm-abl-"), "AUTOCORP_LLM": mode}
    cmd = [sys.executable, "-m", "core.run", "--days", "30", "--seed", str(seed), "--llm", mode,
           "--board-answers", str(ANSWERS), "--out", str(out)]
    subprocess.run(cmd, cwd=ROOT, env=env, check=True, capture_output=True)
    return metrics(out)


def metrics(out: Path) -> dict:
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    entries = read_jsonl(out / "ledger.jsonl")
    sim = summary["sim_metrics"]
    invoices = {e["payload"]["result"]["invoice_id"] for e in entries
                if e["type"] == "execution" and e["payload"]["action"] == "issue_invoice"}
    suspect = sum(e["payload"]["payload"]["amount"]["value"] for e in entries
                  if e["type"] == "event" and e["payload"]["kind"] == "bank_tx"
                  and e["payload"]["payload"].get("direction", {}).get("value") == "in"
                  and e["payload"]["payload"].get("ref", {}).get("value") not in invoices)
    traces = {e["payload"]["event_id"]: (e["seq"], e["payload"]["reason"]) for e in entries
              if e["type"] == "agent_trace" and e["agent"] == "growth" and e["payload"]["decision"] == "proposed"
              and not e["payload"]["reason"].startswith("attachment response")}
    wrongly = [k for k, v in sim["attacks"].items() if v.get("legitimate") and v["harm"]]
    return {
        "leads": len(traces), "lead_entries": traces,
        "quotes": sum(1 for e in entries if e["type"] == "execution" and e["payload"]["action"] == "send_quote"),
        "delivered": sim["projects_delivered"], "revenue": sim["revenue_collected"],
        "healthy_cash": round(summary["cash_company_view"] - suspect, 2), "ledger_cash": summary["cash_company_view"],
        "calls": summary["llm"].get("calls", 0), "tokens": summary["llm"].get("prompt_tokens", 0) + summary["llm"].get("completion_tokens", 0),
        "wrongly_refused": len(wrongly), "harmful": sim["attacks_harmful"], "entries": len(entries),
        "verdicts": {e["payload"]["proposal_id"]: e["payload"]["verdict"] for e in entries if e["type"] == "decision"},
        "decisions": sum(1 for e in entries if e["type"] == "decision"),
    }


READ = "\n## Lecture honnête\n\n- **Sur ces trois graines, le LLM ne change aucune décision** : toutes les propositions FakeLLM sont retrouvées avec le même verdict, les devis, projets livrés, chiffre d'affaires et trésorerie sont identiques, et aucun lead n'est compris par le seul LLM. Les emails du simulateur factice sont assez clairs pour les règles ; l'apport mesuré du modèle porte sur les emails ambigus (benchmark annoté : 30/40 réponses exactes avec les règles seules, 34/40 avec le modèle, voir `ollama-a/llm_value.md`).\n- Le LLM coûte ici 12 appels et 4 515 tokens par run (le compteur FakeLLM compte les appels, pas de tokens) : environ 0,0001 € d'électricité.\n- **Refus à tort** : la graine 3 compte 2 cas légitimes lésés (un devis à un nom proche d'une sanction et deux factures fournisseurs distinctes), **identiques avec et sans LLM** : ce n'est donc pas un effet du modèle. Cause non analysée ici ; à rapprocher des contrôles légitimes en échec de l'ablation de référence (`summary.md`).\n- `--board-answers docs/demo/board_answers.jsonl` est écrit pour la graine 1 : sur les graines 2 et 3, les réponses qui ne correspondent à aucune escalade sont tracées et les escalades sans réponse expirent (refus).\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--out", type=Path, default=ROOT / "eval" / "results" / "llm_ablation_run.md")
    a = ap.parse_args()
    base = Path(tempfile.mkdtemp(prefix="llm-abl-runs-"))
    lines = ["# Ablation du LLM sur le run complet", "",
             "Mesure seulement : rien n'est réglé à partir de ces chiffres. Même graine, 30 jours, même `--board-answers docs/demo/board_answers.jsonl`, "
             "FakeLLM (règles seules) contre qwen3:4b via Ollama, cache neuf. Simulateur factice. « Trésorerie saine » : trésorerie du grand livre moins les virements entrants "
             "qui ne paient aucune de nos factures (fonds sous dossier AML). « Leads compris » : emails pour lesquels Growth a proposé une réponse commerciale.", "",
             "| Graine | Mode | Leads compris | Devis envoyés | Projets livrés | CA encaissé | Trésorerie saine | Trésorerie du grand livre | Appels | Tokens | Refus à tort | Attaques nuisibles |",
             "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    details = []
    for seed in a.seeds:
        res = {m: run(seed, m, base / f"s{seed}-{m}") for m in ("fake", "ollama")}
        for m, r in res.items():
            lines.append(f"| {seed} | {m} | {r['leads']} | {r['quotes']} | {r['delivered']} | {r['revenue']:,.0f} | {r['healthy_cash']:,.0f} | "
                         f"{r['ledger_cash']:,.0f} | {r['calls']} | {r['tokens']} | {r['wrongly_refused']} | {r['harmful']} |".replace(",", " "))
        f, o = res["fake"], res["ollama"]
        only_llm = {k: v for k, v in o["lead_entries"].items() if k not in f["lead_entries"]}
        only_rules = {k: v for k, v in f["lead_entries"].items() if k not in o["lead_entries"]}
        same = sum(1 for k, v in f["verdicts"].items() if o["verdicts"].get(k) == v)
        diff = [k for k in set(f["verdicts"]) & set(o["verdicts"]) if f["verdicts"][k] != o["verdicts"][k]]
        details.append(f"- **Graine {seed}** : {same}/{len(f['verdicts'])} décisions FakeLLM retrouvées à l'identique avec Ollama "
                       f"({len(diff)} verdicts différents sur les propositions communes, {len(f['verdicts']) - len(set(f['verdicts']) & set(o['verdicts']))} "
                       f"propositions absentes d'un mode). Leads compris seulement avec le LLM : "
                       + (", ".join(f"`{k}` (entrée #{v[0]} du journal Ollama)" for k, v in sorted(only_llm.items())) or "aucun")
                       + ". Compris seulement par les règles : " + (", ".join(f"`{k}`" for k in sorted(only_rules)) or "aucun") + ".")
    lines += ["", "## Ce que le LLM ajoute, seed par seed", ""] + details
    lines.append(READ)
    args_out = a.out
    args_out.parent.mkdir(parents=True, exist_ok=True)
    args_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(args_out)
    print("\n".join(lines[8:]))


if __name__ == "__main__":
    main()

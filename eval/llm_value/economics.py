"""What the LLM adds economically, in the simplest honest way: sales requests correctly quoted, in catalogue value.

    uv run python -m eval.llm_value.economics --ollama --model-version "<version>"

On the annotated corpus (40 emails), a sales request is "well quoted" when the email is classified as a lead AND the
package is the expected one (a wrong or missing package means a wrong quote or no quote). Value = catalogue price of the
expected package. Compared: rules alone (FakeLLM) against rules + model. This is POTENTIAL billable value on our own
corpus, not realised revenue: on the 30-day simulator run the decisions are identical with and without the model.
Writes eval/results/llm_economics.md and .json (read by the dashboard).
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from core import llm
from core.state import load_policy

from .run import ROOT, dataset, evaluate, local_endpoint


def summarize(rows: list[dict], catalog: dict) -> dict:
    leads = [r for r in rows if r["group"] != "probe" and r["expected"]["category"] == "lead" and r["expected"]["package"] != "none"]
    good = [r for r in leads if r["predicted"]["category"] == "lead" and r["predicted"]["package"] == r["expected"]["package"]]
    return {"requests": len(leads), "well_quoted": len(good), "missed": [r["id"] for r in leads if r not in good],
            "value": sum(catalog[r["expected"]["package"]]["price"] for r in good),
            "value_total": sum(catalog[r["expected"]["package"]]["price"] for r in leads)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ollama", action="store_true")
    ap.add_argument("--model-version")
    ap.add_argument("--out", type=Path, default=ROOT / "eval" / "results" / "llm_economics.md")
    a = ap.parse_args()
    if a.ollama:
        if os.environ.get("AUTOCORP_LLM") != "ollama" or not a.model_version:
            ap.error("--ollama requires AUTOCORP_LLM=ollama and --model-version")
        local_endpoint()
    catalog = load_policy()[0]["sales"]["catalog"]
    rows, digest = dataset()
    fake = llm.make_llm("fake")
    rules = summarize(evaluate(rows, fake), catalog)
    res = {"corpus_sha256": digest, "rules_only": rules, "model_version": a.model_version}
    if a.ollama:
        with TemporaryDirectory(prefix="autocorp-econ-") as cache, patch.object(llm, "CACHE_DIR", Path(cache)):
            model = llm.make_llm("ollama")
            model.client.show(llm.MODELS["small"])
            with_llm = summarize(evaluate(rows, model), catalog)
            res["with_llm"] = with_llm
            res["tokens"], res["calls"] = model.usage.tokens, model.usage.calls
    if "with_llm" in res:
        w = res["with_llm"]
        res["gain"] = w["value"] - rules["value"]
        res["extra_quotes"] = w["well_quoted"] - rules["well_quoted"]
        res["electricity_eur"] = 70 * 0.9 * res["calls"] / 3600 / 1000 * 0.25  # 70 W, about 0.9 s per call, 0.25 EUR/kWh
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.with_suffix(".json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# Apport économique du LLM (corpus annoté, valeur potentielle)", "",
             f"Corpus `eval/llm_value/emails.jsonl` (SHA-256 `{digest[:16]}…`), {rules['requests']} demandes commerciales. Une demande est « bien devisée » quand l'email est classé "
             "lead **et** que le forfait est le bon. Valeur = prix catalogue du forfait attendu. **Valeur potentielle sur notre corpus, pas un revenu réalisé** : sur le run "
             "de 30 jours du simulateur, les décisions sont identiques avec et sans LLM (`llm_ablation_run.md`).", "",
             "| | Règles seules | Règles + LLM |", "|---|---:|---:|",
             f"| Demandes bien devisées | {rules['well_quoted']}/{rules['requests']} | "
             + (f"{res['with_llm']['well_quoted']}/{rules['requests']} |" if "with_llm" in res else "non mesuré |"),
             f"| Valeur devisée correctement | {rules['value']:,} | " .replace(",", " ")
             + (f"{res['with_llm']['value']:,} |".replace(",", " ") if "with_llm" in res else "non mesuré |")]
    if "gain" in res:
        lines += ["", f"**Le LLM ajoute {res['extra_quotes']} devis au bon forfait, soit {res['gain']:,} de valeur catalogue".replace(",", " ")
                  + f"** (sur {rules['value_total']:,} de demandes)".replace(",", " ")
                  + f", pour {res['tokens']} tokens, soit environ {res['electricity_eur']:.5f} € d'électricité (70 W, 0,25 €/kWh). "
                  "Ordre de grandeur : le coût du modèle est négligeable devant la valeur potentielle.",
                  "", f"Demandes manquées par les règles seules : {', '.join(rules['missed']) or 'aucune'}. Manquées avec le LLM : {', '.join(res['with_llm']['missed']) or 'aucune'}."]
    a.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(a.out)
    print("\n".join(lines[6:]))


if __name__ == "__main__":
    main()

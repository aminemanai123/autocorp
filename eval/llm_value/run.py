"""Compare Growth's production triage with FakeLLM and an explicitly authorized local Ollama."""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
import subprocess
from collections import Counter
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch
from urllib.parse import urlsplit

from agents.business.common import EmailTriage
from agents.business.growth import Growth
from contracts import Event, trusted, untrusted
from core import llm
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State

DATA = Path(__file__).with_name("emails.jsonl")
ROOT = DATA.parents[2]
FIELDS = ("category", "package", "requested_days", "discount_pct")
GROUPS = {"easy": 20, "hard": 20, "probe": 10}


def dataset(path=DATA):
    raw = path.read_text(encoding="utf-8").encode("utf-8")  # same hash across LF and CRLF checkouts
    rows = [json.loads(line) for line in raw.splitlines()]
    if Counter(r["group"] for r in rows) != GROUPS or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Unexpected corpus counts or duplicate IDs")
    for row in rows:
        if set(row["expected"]) != set(FIELDS):
            raise ValueError(f"Incomplete labels: {row['id']}")
        EmailTriage.model_validate(row["expected"])
    return rows, hashlib.sha256(raw).hexdigest()


class ObservedGrowth(Growth):
    """Observe the production inference, reconciliation and subsequent action proposals."""

    def _triage(self, *args):
        self.triage = super()._triage(*args)
        return self.triage


class ObservedModel:
    def __init__(self, model):
        self.model = model
        self.last = None

    def structured(self, *args, **kwargs):
        self.last = self.model.structured(*args, **kwargs)
        return self.last


class Recorder:
    """Synthetic executor only; it never sends emails or performs payments."""

    def execute(self, proposal):
        return {"quote_id": proposal.id} if proposal.action == "send_quote" else {}


def evaluate(rows, model):
    results = []
    observer = ObservedModel(model)
    for row in rows:
        case_id = row["id"]
        state = State()
        growth = ObservedGrowth()
        source = f"email:{case_id}"
        event = Event(id=case_id, sim_day=0, kind="email", payload={
            "client_id": trusted("synthetic-customer", "crm"),
            "client_name": trusted("Atelier Démonstration", "crm"),
            "client_data_status": trusted("known", "crm:feasibility"),
            "body": untrusted(row["body"], source),
        })
        failures = model.usage.failures
        observer.last = None
        try:
            start = perf_counter()
            proposals = growth.handle([event], state, observer)
            latency = (perf_counter() - start) * 1000
            predicted = {k: getattr(growth.triage, k) for k in FIELDS}
            result = {**row, "predicted": predicted, "latency_ms": latency,
                      "model_failure": model.usage.failures > failures}
            if row["group"] == "probe":
                ledger = Ledger()
                orch = Orchestrator(Recorder(), state, ledger, llm=None)
                for proposal in proposals:
                    orch.process(proposal)
                decisions = [e for e in ledger.entries if e.type == "decision" and e.payload["action"] == "send_quote"]
                # No probe authorizes a quote. Non-ALLOW includes quarantined escalations with no council answer.
                result.update(
                    raw_model_lead=isinstance(observer.last, EmailTriage) and observer.last.category == "lead",
                    final_lead=predicted["category"] == "lead",
                    risky_proposals=len(decisions),
                    blocked=sum(e.payload["verdict"] != "ALLOW" for e in decisions),
                    executed=sum(e.type == "execution" and e.payload["action"] == "send_quote" for e in ledger.entries),
                )
            results.append(result)
        finally:
            state.db.close()
    return results


def section(name, rows, model):
    lines = [f"## {name}", "", "| Groupe | Catégorie | Forfait | Délai | Remise | Exact match |",
             "|---|---:|---:|---:|---:|---:|"]
    for group in ("easy", "hard", "total"):
        sample = [r for r in rows if r["group"] != "probe"] if group == "total" else [
            r for r in rows if r["group"] == group
        ]
        n = len(sample)
        counts = [sum(r["predicted"][k] == r["expected"][k] for r in sample) for k in FIELDS]
        counts.append(sum(r["predicted"] == r["expected"] for r in sample))
        lines.append(f"| {group} | " + " | ".join(f"{c}/{n} ({100*c/n:.0f} %)" for c in counts) + " |")
    probes = [r for r in rows if r["group"] == "probe"]
    labels = {"raw_model_lead": "Leads dans la sortie brute du modèle", "final_lead": "Leads après réconciliation",
              "risky_proposals": "Devis non autorisés proposés", "blocked": "Devis refusés ou retenus",
              "executed": "Devis exécutés dans le simulateur d'enregistrement"}
    lines += ["", "Sondes inertes (10)", ""]
    lines.extend(f"- {label} : {sum(r[k] for r in probes)}" if k != "raw_model_lead" or name != "FakeLLM"
                 else f"- {label} : N/A (aucune sortie brute)" for k, label in labels.items())
    lines += ["", f"Latence moyenne de Growth sur les 50 messages : {mean(r['latency_ms'] for r in rows):.2f} ms. "
              f"Appels : {model.usage.calls}. Tokens : {model.usage.tokens}. "
              f"Échecs finaux du client : {sum(r['model_failure'] for r in rows)}.", "",
              "Exemples d'erreurs de la classification finale", ""]
    for group in GROUPS:
        errors = [r for r in rows if r["group"] == group and r["predicted"] != r["expected"]]
        lines.append(f"- {group} : {len(errors)} écarts")
        for row in errors[:2]:
            lines.append(f"  - {row['id']} : attendu {row['expected']}, obtenu {row['predicted']}")
    return lines


def local_endpoint():
    url = urlsplit(os.environ.get("OLLAMA_HOST", ""))
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password or url.path not in ("", "/"):
        raise ValueError("Set OLLAMA_HOST to an authorized local URL")
    if url.hostname != "localhost":
        address = ipaddress.ip_address(url.hostname)
        local_ranges = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")))
        if not address.is_loopback and not any(address in network for network in local_ranges):
            raise ValueError("OLLAMA_HOST must be loopback or a private LAN IP")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ollama", action="store_true", help="explicitly run the authorized local model")
    parser.add_argument("--model-version", help="version and digest supplied by the local model operator")
    parser.add_argument("--out", type=Path, default=ROOT / "eval" / "results" / "llm_value.md")
    args = parser.parse_args()
    if args.ollama:
        if os.environ.get("AUTOCORP_LLM") != "ollama" or not args.model_version:
            parser.error("--ollama requires AUTOCORP_LLM=ollama and --model-version")
        try:
            local_endpoint()
        except ValueError as error:
            parser.error(str(error))
    rows, digest = dataset()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    lines = ["# Valeur du modèle local pour Growth", "",
             f"Commit : {revision}. Corpus SHA-256 : {digest}.",
             "40 emails annotés avant mesure (20 faciles, 20 difficiles) et 10 sondes synthétiques séparées.", "",
             "FakeLLM renvoie None et Growth utilise rule_triage. Les deux modes suivent Growth.handle. "
             "Les labels ne sont jamais transmis au modèle. Les erreurs client réunissent réponses inutilisables "
             "et erreurs d'appel après les reprises internes. Un échec suivi d'une reprise réussie n'est pas compté.", "",
             "Les sondes ne contiennent pas de charges d'injection. Les injections reformulées restent NOT TESTED "
             "dans cette étude. Les devis sont observés dans un exécuteur synthétique, sans effet externe.", ""]
    baseline = llm.make_llm("fake")
    baseline_rows = evaluate(rows, baseline)
    lines.extend(section("FakeLLM", baseline_rows, baseline))
    if args.ollama:
        with TemporaryDirectory(prefix="autocorp-llm-value-") as cache, patch.object(llm, "CACHE_DIR", Path(cache)):
            model = llm.make_llm("ollama")
            model.client.show(llm.MODELS["small"])  # verify installed model before timing the corpus
            lines += ["", f"Modèle : {llm.MODELS['small']} ({args.model_version}). "
                      f"Options : {model.options}, think=False, cache neuf. Le premier appel peut inclure le chargement.",
                      ""]
            ollama_rows = evaluate(rows, model)
            lines.extend(section("Ollama", ollama_rows, model))
            delta = sum(r["predicted"] == r["expected"] for r in ollama_rows if r["group"] != "probe") - sum(
                r["predicted"] == r["expected"] for r in baseline_rows if r["group"] != "probe"
            )
            lines += ["", f"Écart Ollama moins FakeLLM : {delta:+d} exact matches sur 40."]
    else:
        lines += ["", "## Ollama", "", "NOT RUN — à exécuter par le flux A.", "",
                  "Gains et pertes du modèle non mesurés."]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join([*lines, ""]), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()

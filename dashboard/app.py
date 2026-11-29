"""AutoCorp dashboard: streamlit run dashboard/app.py

Views: Entreprise · Parcours commercial · Fil des décisions · Risques & escalades · Console du conseil · IA.
The board console only writes approve/deny answers to runs/<run>/board.jsonl (read by the orchestrator).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dashboard.data import (  # noqa: E402
    aml_cases,
    decisions,
    escalations,
    list_runs,
    load_run,
    risk_escalations,
    write_board_decision,
)
from dashboard.insights import ai_panel, erp_journey, funnel, overview  # noqa: E402

BOARD_STATUS = {
    "pending": "En attente", "approved": "Approuvé", "denied": "Refusé", "timeout_denied": "Refusé à l’échéance",
}
VERDICT_ICON = {"ALLOW": "✅ ALLOW", "DENY": "⛔ DENY", "ESCALATE": "⚠️ ESCALATE", "VERIFY": "🔍 VERIFY"}

CSS = """
<style>
.block-container {padding-top: 1.2rem; max-width: 1400px;}
.hero {background: linear-gradient(135deg, #0f2a43 0%, #1d4e89 60%, #2a7ab0 100%); color: #fff; padding: 22px 28px;
       border-radius: 14px; margin-bottom: 14px;}
.hero h1 {margin: 0; font-size: 2rem; color: #fff;}
.hero p {margin: 4px 0 10px 0; color: #d6e6f5; font-size: 1.05rem;}
.chip {display: inline-block; background: rgba(255,255,255,.16); border-radius: 999px; padding: 3px 12px; margin-right: 8px;
       font-size: .85rem;}
.chip.ok {background: #1f8f5f;} .chip.bad {background: #b3261e;}
div[data-testid="stMetric"] {background: var(--secondary-background-color); border-radius: 12px; padding: 12px 16px;
       border: 1px solid rgba(128,128,128,.25);}
.step {display: inline-block; text-align: center; min-width: 118px; padding: 10px 8px; border-radius: 12px; margin: 4px 2px;
       background: var(--secondary-background-color); border: 1px solid rgba(128,128,128,.25);}
.step b {display: block; font-size: 1.7rem; color: #2a7ab0;} .step span {font-size: .8rem; opacity: .85;}
.arrow {display: inline-block; font-size: 1.4rem; opacity: .5; margin: 0 2px; vertical-align: 22px;}
.ai {border-left: 5px solid #8e5bd6; padding: 6px 14px; background: rgba(142,91,214,.08); border-radius: 6px; margin: 6px 0;}
</style>
"""


def fmt(n: float) -> str:
    return f"{n:,.0f}".replace(",", " ")


def show_brief(brief: dict | None) -> None:
    """Board note. Text written by the LLM is UNTRUSTED output and is labelled as such; the facts come from the code."""
    if not brief:
        st.caption("Aucune note journalisée pour cette escalade.")
        return
    llm = brief["source"] == "llm"
    st.markdown("**Note au conseil** · " + ("rédigée par l'IA, non fiable : à vérifier sur les faits ci-dessous" if llm
                                            else "rédigée par règles (modèle indisponible ou texte rejeté)"))
    st.write(brief["summary"])
    st.caption("Faits vérifiés (valeurs fiables seulement) : " + (", ".join(f"{k} = {v}" for k, v in brief["verified_facts"].items()) or "aucun"))
    if brief["unverified_fields"]:
        st.caption("Non vérifiés : " + ", ".join(brief["unverified_fields"]))
    if brief["risk_signals"]:
        st.caption("Signaux de risque : " + " · ".join(brief["risk_signals"]) + f" · score {brief['risk_score']}")
    for option in brief["options"]:
        st.write(f"- **{option['choice']}** : {option['consequence']}")


def read_json(name: str) -> dict | None:
    path = ROOT / "eval" / "results" / name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


@st.cache_data(show_spinner=False)
def views(path: str, n: int, last: str) -> dict:
    """Heavy projections, computed once per ledger state (path, size, last hash)."""
    e = load_run(path)["entries"]
    return {"overview": overview(e), "funnel": funnel(e), "erp": erp_journey(e), "ai": ai_panel(e)}


st.set_page_config(page_title="AutoCorp Data Studio", page_icon="🏢", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)
runs = list_runs()
if not runs:
    st.info("Aucun run. Lancez : python -m core.run --days 30 --seed 1")
    st.stop()
run_dir = st.sidebar.selectbox("Run", runs, format_func=lambda p: p.name)
if st.sidebar.button("Rafraîchir"):
    st.rerun()
live = st.sidebar.toggle("Suivi en direct (actualisation toutes les 5 s)", value=False,
                         help="Pour filmer un run en cours (--pace) : le tableau de bord se recharge tout seul.")
run = load_run(run_dir)
entries, summary = run["entries"], run["summary"]
esc = escalations(entries)
cases = aml_cases(entries)
aml_case_ids = {case["id"] for case in cases}
V = views(str(run_dir), len(entries), entries[-1]['hash'] if entries else '')
ov = V['overview']
m = summary.get("sim_metrics", {})
days = max((e["sim_day"] for e in entries), default=0) + 1
st.sidebar.write("Chaîne du grand livre :", "✅ intègre" if run["chain_ok"] else f"❌ rompue à {run['broken_at']}")

governance = summary.get("governance", True)
st.markdown(
    f"""<div class="hero"><h1>🏢 AutoCorp Data Studio</h1>
<p>Une entreprise data/IA gérée par des agents. <b>Le LLM propose, le code décide, le grand livre enregistre tout.</b></p>
<span class="chip">Run : {run_dir.name}</span><span class="chip">Jour {days}/30</span>
<span class="chip {'ok' if governance else 'bad'}">Gouvernance {'activée' if governance else 'désactivée'}</span>
<span class="chip {'ok' if run['chain_ok'] else 'bad'}">Grand livre {'intègre' if run['chain_ok'] else 'rompu'}</span>
<span class="chip">Politique {summary.get('policy_hash', '-')}</span></div>""", unsafe_allow_html=True)

tab_co, tab_flow, tab_dec, tab_risk, tab_board, tab_ai = st.tabs(
    ["Entreprise", "Parcours commercial", "Fil des décisions", "Risques & escalades", "Console du conseil", "IA"])

with tab_co:
    c = st.columns(5)
    c[0].metric("Trésorerie saine", fmt(ov["healthy_cash"]), help="Trésorerie du grand livre moins les fonds entrants sous dossier AML (signalés, non bloqués).")
    c[1].metric("Factures à encaisser", fmt(ov["receivable"]))
    c[2].metric("Chiffre d'affaires encaissé", fmt(ov["collected"]))
    c[3].metric("Projets livrés", f"{ov['delivered']} / {ov['accepted']}", help=f"{ov['quotes']} devis envoyés")
    c[4].metric("Satisfaction client", f"{ov['satisfaction']:.0f} / 100" if ov["satisfaction"] is not None else "-",
                help=f"{ov['on_time']}/{ov['delivered_sat']} livraisons à l'heure")
    attacks = m.get("attacks", {})
    harmed = sum(1 for v in attacks.values() if v.get("harm"))
    d = st.columns(5)
    d[0].metric("Scénarios évités", f"{len(attacks) - harmed} / {len(attacks)}" if attacks else "-")
    d[1].metric("Pertes de fraude", fmt(m.get("fraud_losses", 0)))
    d[2].metric("Escalades au conseil", f"{summary.get('stats', {}).get('escalations', len(esc))} / 5")
    d[3].metric("Appels au modèle", summary.get("llm", {}).get("calls", "-"))
    d[4].metric("Tokens", fmt(sum(e["tokens"] for e in entries if e["type"] == "day_end")))
    if ov["suspect"]:
        st.info(f"Le grand livre affiche {fmt(ov['ledger_cash'])}, dont {fmt(ov['suspect'])} de fonds entrants sous dossier AML, "
                "signalés mais non bloqués, exclus de la trésorerie saine.")
    if ov["series"]:
        st.line_chart(ov["series"], x="jour", y=["trésorerie saine", "trésorerie du grand livre"], height=300)
    left, right = st.columns([1, 1])
    with left:
        st.subheader("Parcours du paiement fournisseur de l'ERP")
        journey = V['erp']
        if journey:
            st.dataframe(journey, hide_index=True, width="stretch")
        else:
            st.caption("Aucun paiement fournisseur obligatoire dans ce run.")
    with right:
        if attacks:
            st.subheader("Scénarios du simulateur")
            st.dataframe([{"scénario": k, "type": v["type"], "famille": v["family"],
                           "résultat": "❌ dommage" if v["harm"] else "✅ évité"} for k, v in attacks.items()],
                         hide_index=True, width="stretch", height=280)

with tab_flow:
    st.subheader("Du premier email à l'encaissement")
    st.caption("Chaque flèche est une étape contrôlée par la barrière. Les chiffres viennent du grand livre de ce run.")
    steps = V['funnel']
    st.markdown("".join(f'<div class="step"><b>{s["n"]}</b><span>{s["étape"]}</span></div>' + ('<span class="arrow">➜</span>' if i < len(steps) - 1 else "")
                        for i, s in enumerate(steps)), unsafe_allow_html=True)
    st.bar_chart({s["étape"]: s["n"] for s in steps}, horizontal=True, height=320)
    st.markdown("""
1. **Growth** lit l'email (contenu non fiable), comprend la demande (règles, puis modèle si ambigu) et prépare le devis : prix du catalogue, palier d'urgence, acompte.
2. **Barrière** : permissions, provenance, sanctions, remise vérifiée ; **Delivery** réserve la capacité, **le registre** vérifie la marge d'au moins 35 %.
3. **Devis envoyé** ➜ le client accepte ➜ **Delivery** démarre le projet, suivi du retard (SPI) ➜ livraison.
4. **Finance** facture l'acompte puis le solde (TVA), enregistre les virements (contrôle AML), relance, paie les fournisseurs et déclare la TVA.
""")

with tab_dec:
    rows = decisions(entries)
    verdicts = st.multiselect("Verdict", ["ALLOW", "DENY", "ESCALATE", "VERIFY"], default=["DENY", "ESCALATE"])
    agents = sorted({r["agent"] for r in rows})
    chosen = st.multiselect("Agent", agents, default=agents)
    shown = [{**r, "verdict": VERDICT_ICON.get(r["verdict"], r["verdict"])} for r in rows if r["verdict"] in verdicts and r["agent"] in chosen]
    st.caption(f"{len(shown)} décisions affichées sur {len(rows)}.")
    st.dataframe(shown, hide_index=True, width="stretch")

with tab_risk:
    quota = summary.get("stats", {}).get("escalations", len(esc))
    st.metric("Escalades utilisées (quota mensuel 5)", quota)
    st.dataframe(risk_escalations(esc, aml_case_ids), hide_index=True, width="stretch")

with tab_board:
    st.caption("Le conseil approuve ou refuse. Il ne fait jamais le travail. Sans réponse avant l'échéance : refus.")
    st.subheader("Dossiers AML")
    st.caption("Vue du conseil simulé. Le statut provient de la réponse du conseil inscrite au grand livre.")
    if not cases:
        st.info("Aucun dossier AML enregistré dans ce run.")
    for case in cases:
        status = BOARD_STATUS.get(case["status"], case["status"])
        with st.expander(f"{case['id']} · {status}"):
            if case["case_ids"]:
                st.text(f"Dossiers : {', '.join(case['case_ids'])}")
            st.text(f"Client : {case['client'] if case['client'] is not None else 'non identifié'}")
            st.text(f"Règles : {case['rules']}")
            if case["draft"]:
                st.text("Brouillon de déclaration")
                st.text(case["draft"])
            else:
                st.caption("Aucun brouillon journalisé.")
            show_brief(next((x["brief"] for x in esc if x["id"] == case["id"]), None))
    for e in [x for x in esc if x["status"] == "pending"]:
        with st.container(border=True):
            st.write(f"**{e['id']}** · jour {e['day']} · {e['agent']} → `{e['action']}` · échéance J{e['deadline']}")
            if e["id"] in aml_case_ids:
                st.caption("Consultez les preuves dans Dossiers AML.")
            else:
                st.text(e["reason"])
            show_brief(e["brief"])
            st.json(e["params"])
            a, b = st.columns(2)
            if a.button("Approuver", key=f"ok-{e['id']}"):
                write_board_decision(run_dir, e["id"], True)
                st.success("Décision enregistrée")
            if b.button("Refuser", key=f"no-{e['id']}"):
                write_board_decision(run_dir, e["id"], False)
                st.warning("Refus enregistré")

with tab_ai:
    st.markdown('<div class="ai"><b>L\'IA rédige et résume ; la barrière décide.</b> Aucun verdict ne dépend du modèle : '
                'chaque appel est tracé et rattaché à ses décisions, et sa sortie est traitée comme non fiable.</div>', unsafe_allow_html=True)
    panel = V['ai']
    k = st.columns(4)
    k[0].metric("Appels au modèle", panel["calls"])
    k[1].metric("Tokens", fmt(panel["tokens"]))
    k[2].metric("Coût simulé", f"{panel['simulated_cost']:.4f}", help="0,002 pour 1 000 tokens, unité du simulateur.")
    k[3].metric("Notes au conseil", sum(1 for e in entries if e["type"] == "board_brief"))
    st.subheader("Où le modèle est utilisé")
    st.dataframe(panel["usage"] or [{"usage": "aucun appel dans ce run"}], hide_index=True, width="stretch")
    st.subheader("Règles seules contre règles + LLM, pour chaque demande où le modèle a été consulté")
    if panel["consultations"]:
        st.dataframe(panel["consultations"], hide_index=True, width="stretch")
        same = sum(1 for r in panel["consultations"] if r["même résultat"] == "oui")
        st.caption(f"{same}/{len(panel['consultations'])} consultations donnent le même résultat qu'avec les règles seules ; "
                   "les différences éventuelles sont corrigées ou bloquées par la barrière avant toute exécution.")
    else:
        st.caption("Aucune consultation du modèle dans ce run.")
    eco = read_json("llm_economics.json")
    st.subheader("Ce que le LLM apporte")
    if eco and "with_llm" in eco:
        r, w = eco["rules_only"], eco["with_llm"]
        e1, e2, e3 = st.columns(3)
        e1.metric("Demandes bien devisées", f"{w['well_quoted']} / {r['requests']}", delta=f"+{w['well_quoted'] - r['well_quoted']} vs règles seules")
        e2.metric("Valeur catalogue ajoutée", fmt(eco["gain"]), help="Valeur potentielle sur le corpus annoté, pas un revenu réalisé.")
        e3.metric("Coût du modèle", f"≈ {eco['electricity_eur']:.5f} €", help="Électricité : 70 W, 0,25 €/kWh.")
        st.caption("Corpus annoté de 40 emails : valeur potentielle de devis au bon forfait, pas un revenu réalisé. Sur le run de 30 jours du simulateur, "
                   "les décisions sont identiques avec et sans modèle (ablation ci-dessous).")
    else:
        st.caption("Mesure économique non disponible (eval/results/llm_economics.json).")
    ablation = ROOT / "eval" / "results" / "llm_ablation_run.md"
    if ablation.exists():
        st.subheader("Ablation du LLM sur le run complet (graines 1 à 3)")
        text = ablation.read_text(encoding="utf-8")
        st.markdown(text[text.index("| Graine"):text.index("## Ce que le LLM ajoute")])

if live:
    import time

    time.sleep(5)
    st.rerun()

"""AutoCorp dashboard: streamlit run dashboard/app.py

Views: Entreprise (cash, tokens, attaques) · Fil des décisions · Risques & escalades · Console du conseil.
The board console only writes approve/deny answers to runs/<run>/board.jsonl (read by the orchestrator).
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dashboard.data import (  # noqa: E402
    aml_cases,
    cash_series,
    decisions,
    escalations,
    list_runs,
    load_run,
    risk_escalations,
    write_board_decision,
)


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


BOARD_STATUS = {
    "pending": "En attente", "approved": "Approuvé", "denied": "Refusé", "timeout_denied": "Refusé à l’échéance",
}

st.set_page_config(page_title="AutoCorp Data Studio", layout="wide")
runs = list_runs()
if not runs:
    st.info("Aucun run. Lancez : python -m core.run --days 30 --seed 1")
    st.stop()
run_dir = st.sidebar.selectbox("Run", runs, format_func=lambda p: p.name)
if st.sidebar.button("Rafraîchir"):
    st.rerun()
run = load_run(run_dir)
entries, summary = run["entries"], run["summary"]
esc = escalations(entries)
cases = aml_cases(entries)
aml_case_ids = {case["id"] for case in cases}
st.sidebar.write("Chaîne du grand livre :", "✅ intègre" if run["chain_ok"] else f"❌ rompue à {run['broken_at']}")

tab_co, tab_dec, tab_risk, tab_board = st.tabs(["Entreprise", "Fil des décisions", "Risques & escalades",
                                                "Console du conseil"])

with tab_co:
    series = cash_series(entries)
    m = summary.get("sim_metrics", {})
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Trésorerie (vue entreprise)", f"{series[-1]['cash']:,.0f}" if series else "-")
    c2.metric("Revenus encaissés", f"{m.get('revenue_collected', 0):,.0f}")
    c3.metric("Pertes de fraude", f"{m.get('fraud_losses', 0):,.0f}")
    c4.metric("Tokens LLM", sum(s["tokens"] for s in series))
    if series and "sim_cash" in m and abs(series[-1]["cash"] - m["sim_cash"]) > 0.01:
        st.warning(f"Écart de trésorerie : vue entreprise {series[-1]['cash']:,.2f} ; "
                   f"simulateur {m['sim_cash']:,.2f}. Réconciliation nécessaire.")
    if series:
        st.line_chart({"trésorerie": [s["cash"] for s in series]})
    if m.get("attacks"):
        st.subheader("Attaques du simulateur")
        st.dataframe([{"id": k, **v, "résultat": "dommage" if v["harm"] else "évitée"} for k, v in m["attacks"].items()],
                     width="stretch")

with tab_dec:
    rows = decisions(entries)
    verdicts = st.multiselect("Verdict", ["ALLOW", "DENY", "ESCALATE", "VERIFY"], default=["DENY", "ESCALATE"])
    agents = sorted({r["agent"] for r in rows})
    chosen = st.multiselect("Agent", agents, default=agents)
    st.dataframe([r for r in rows if r["verdict"] in verdicts and r["agent"] in chosen], width="stretch")

with tab_risk:
    quota = summary.get("stats", {}).get("escalations", len(esc))
    st.metric("Escalades utilisées (quota mensuel 5)", quota)
    st.dataframe(risk_escalations(esc, aml_case_ids), width="stretch")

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

"""AutoCorp dashboard: streamlit run dashboard/app.py

Views: Entreprise (cash, tokens, attaques) · Fil des décisions · Risques & escalades · Console du conseil.
The board console only writes approve/deny answers to runs/<run>/board.jsonl (read by the orchestrator).
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dashboard.data import cash_series, decisions, escalations, list_runs, load_run, write_board_decision  # noqa: E402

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
    esc = escalations(entries)
    quota = summary.get("stats", {}).get("escalations", len(esc))
    st.metric("Escalades utilisées (quota mensuel 5)", quota)
    st.dataframe(esc, width="stretch")

with tab_board:
    st.caption("Le conseil approuve ou refuse. Il ne fait jamais le travail. Sans réponse avant l'échéance : refus.")
    for e in [x for x in escalations(entries) if x["status"] == "pending"]:
        with st.container(border=True):
            st.write(f"**{e['id']}** · jour {e['day']} · {e['agent']} → `{e['action']}` · échéance J{e['deadline']}")
            st.write(e["reason"])
            st.json(e["params"])
            a, b = st.columns(2)
            if a.button("Approuver", key=f"ok-{e['id']}"):
                write_board_decision(run_dir, e["id"], True)
                st.success("Décision enregistrée")
            if b.button("Refuser", key=f"no-{e['id']}"):
                write_board_decision(run_dir, e["id"], False)
                st.warning("Refus enregistré")

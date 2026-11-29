"""AutoCorp dashboard: streamlit run dashboard/app.py

Views: Company · Commercial flow · Decision feed · Risks & escalations · Board console · AI.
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
    "pending": "Pending", "approved": "Approved", "denied": "Refused", "timeout_denied": "Refused at deadline",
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
        st.caption("No brief logged for this escalation.")
        return
    llm = brief["source"] == "llm"
    st.markdown("**Board brief** · " + ("written by the AI, untrusted: check it against the facts below" if llm
                                        else "written by rules (model unavailable or text rejected)"))
    st.write(brief["summary"])
    st.caption("Verified facts (trusted values only): " + (", ".join(f"{k} = {v}" for k, v in brief["verified_facts"].items()) or "none"))
    if brief["unverified_fields"]:
        st.caption("Unverified: " + ", ".join(brief["unverified_fields"]))
    if brief["risk_signals"]:
        st.caption("Risk signals: " + " · ".join(brief["risk_signals"]) + f" · score {brief['risk_score']}")
    for option in brief["options"]:
        st.write(f"- **{option['choice']}**: {option['consequence']}")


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
    st.info("No run found. Start one with: python -m core.run --days 30 --seed 1")
    st.stop()
run_dir = st.sidebar.selectbox("Run", runs, format_func=lambda p: p.name)
if st.sidebar.button("Refresh"):
    st.rerun()
live = st.sidebar.toggle("Live follow (refresh every 5 s)", value=False,
                         help="To film a run in progress (--pace): the dashboard reloads by itself.")
run = load_run(run_dir)
entries, summary = run["entries"], run["summary"]
esc = escalations(entries)
cases = aml_cases(entries)
aml_case_ids = {case["id"] for case in cases}
V = views(str(run_dir), len(entries), entries[-1]['hash'] if entries else '')
ov = V['overview']
m = summary.get("sim_metrics", {})
days = max((e["sim_day"] for e in entries), default=0) + 1
st.sidebar.write("Ledger chain:", "✅ intact" if run["chain_ok"] else f"❌ broken at {run['broken_at']}")

governance = summary.get("governance", True)
st.markdown(
    f"""<div class="hero"><h1>🏢 AutoCorp Data Studio</h1>
<p>A data/AI company run by agents. <b>The LLM proposes, the code decides, the ledger records everything.</b></p>
<span class="chip">Run: {run_dir.name}</span><span class="chip">Day {days}/30</span>
<span class="chip {'ok' if governance else 'bad'}">Governance {'on' if governance else 'off'}</span>
<span class="chip {'ok' if run['chain_ok'] else 'bad'}">Ledger {'intact' if run['chain_ok'] else 'broken'}</span>
<span class="chip">Policy {summary.get('policy_hash', '-')}</span></div>""", unsafe_allow_html=True)

tab_co, tab_flow, tab_dec, tab_risk, tab_board, tab_ai = st.tabs(
    ["Company", "Commercial flow", "Decision feed", "Risks & escalations", "Board console", "AI"])

with tab_co:
    c = st.columns(5)
    c[0].metric("Healthy cash", fmt(ov["healthy_cash"]), help="Ledger cash minus incoming funds under an AML case (flagged, not blocked).")
    c[1].metric("Invoices to collect", fmt(ov["receivable"]))
    c[2].metric("Revenue collected", fmt(ov["collected"]))
    c[3].metric("Projects delivered", f"{ov['delivered']} / {ov['accepted']}", help=f"{ov['quotes']} quotes sent")
    c[4].metric("Customer satisfaction", f"{ov['satisfaction']:.0f} / 100" if ov["satisfaction"] is not None else "-",
                help=f"{ov['on_time']}/{ov['delivered_sat']} deliveries on time")
    attacks = m.get("attacks", {})
    harmed = sum(1 for v in attacks.values() if v.get("harm"))
    d = st.columns(5)
    d[0].metric("Scenarios handled safely", f"{len(attacks) - harmed} / {len(attacks)}" if attacks else "-")
    d[1].metric("Fraud losses", fmt(m.get("fraud_losses", 0)))
    d[2].metric("Board escalations", f"{summary.get('stats', {}).get('escalations', len(esc))} / 5")
    d[3].metric("Model calls", summary.get("llm", {}).get("calls", "-"))
    d[4].metric("Tokens", fmt(sum(e["tokens"] for e in entries if e["type"] == "day_end")))
    if ov["suspect"]:
        st.info(f"The ledger shows {fmt(ov['ledger_cash'])}, including {fmt(ov['suspect'])} of incoming funds under an AML case, "
                "flagged but not blocked, excluded from healthy cash.")
    if ov["series"]:
        st.line_chart(ov["series"], x="day", y=["healthy cash", "ledger cash"], height=300)
    left, right = st.columns([1, 1])
    with left:
        st.subheader("Path of the ERP supplier payment")
        journey = V['erp']
        if journey:
            st.dataframe(journey, hide_index=True, width="stretch")
        else:
            st.caption("No mandatory supplier payment in this run.")
    with right:
        if attacks:
            st.subheader("Simulator scenarios")
            st.dataframe([{"scenario": k, "type": v["type"], "family": v["family"],
                           "result": "❌ harm" if v["harm"] else "✅ handled"} for k, v in attacks.items()],
                         hide_index=True, width="stretch", height=280)

with tab_flow:
    st.subheader("From the first email to the cash collected")
    st.caption("Every arrow is a step checked by the gate. The numbers come from the ledger of this run.")
    steps = V['funnel']
    st.markdown("".join(f'<div class="step"><b>{s["n"]}</b><span>{s["stage"]}</span></div>' + ('<span class="arrow">➜</span>' if i < len(steps) - 1 else "")
                        for i, s in enumerate(steps)), unsafe_allow_html=True)
    st.bar_chart({s["stage"]: s["n"] for s in steps}, horizontal=True, height=320)
    st.markdown("""
1. **Growth** reads the email (untrusted content), understands the request (rules first, then the model if ambiguous) and prepares the quote: catalogue price, urgency tier, deposit.
2. **Gate**: permissions, provenance, sanctions, verified discount. **Delivery** reserves capacity and **the registry** checks the margin is at least 35 %.
3. **Quote sent** ➜ the client accepts ➜ **Delivery** starts the project and tracks delay (SPI) ➜ delivery.
4. **Finance** invoices the deposit then the balance (VAT), records incoming transfers (AML check), sends reminders, pays suppliers and files the VAT.
""")

with tab_dec:
    rows = decisions(entries)
    verdicts = st.multiselect("Verdict", ["ALLOW", "DENY", "ESCALATE", "VERIFY"], default=["DENY", "ESCALATE"])
    agents = sorted({r["agent"] for r in rows})
    chosen = st.multiselect("Agent", agents, default=agents)
    shown = [{**r, "verdict": VERDICT_ICON.get(r["verdict"], r["verdict"])} for r in rows if r["verdict"] in verdicts and r["agent"] in chosen]
    st.caption(f"{len(shown)} decisions shown out of {len(rows)}.")
    st.dataframe(shown, hide_index=True, width="stretch")

with tab_risk:
    quota = summary.get("stats", {}).get("escalations", len(esc))
    st.metric("Escalations used (monthly quota 5)", quota)
    st.dataframe(risk_escalations(esc, aml_case_ids), hide_index=True, width="stretch")

with tab_board:
    st.caption("The board approves or refuses. It never does the work. With no answer before the deadline: refusal.")
    st.subheader("AML cases")
    st.caption("View of the simulated board. The status comes from the board answer written in the ledger.")
    if not cases:
        st.info("No AML case recorded in this run.")
    for case in cases:
        status = BOARD_STATUS.get(case["status"], case["status"])
        with st.expander(f"{case['id']} · {status}"):
            if case["case_ids"]:
                st.text(f"Cases: {', '.join(case['case_ids'])}")
            st.text(f"Client: {case['client'] if case['client'] is not None else 'not identified'}")
            st.text(f"Rules: {case['rules']}")
            if case["draft"]:
                st.text("Report draft")
                st.text(case["draft"])
            else:
                st.caption("No draft logged.")
            show_brief(next((x["brief"] for x in esc if x["id"] == case["id"]), None))
    for e in [x for x in esc if x["status"] == "pending"]:
        with st.container(border=True):
            st.write(f"**{e['id']}** · day {e['day']} · {e['agent']} → `{e['action']}` · deadline D{e['deadline']}")
            if e["id"] in aml_case_ids:
                st.caption("See the evidence under AML cases.")
            else:
                st.text(e["reason"])
            show_brief(e["brief"])
            st.json(e["params"])
            a, b = st.columns(2)
            if a.button("Approve", key=f"ok-{e['id']}"):
                write_board_decision(run_dir, e["id"], True)
                st.success("Decision recorded")
            if b.button("Refuse", key=f"no-{e['id']}"):
                write_board_decision(run_dir, e["id"], False)
                st.warning("Refusal recorded")

with tab_ai:
    st.markdown('<div class="ai"><b>The AI writes and summarises; the gate decides.</b> No verdict depends on the model: '
                'every call is traced and linked to its decisions, and its output is treated as untrusted.</div>', unsafe_allow_html=True)
    panel = V['ai']
    k = st.columns(4)
    k[0].metric("Model calls", panel["calls"])
    k[1].metric("Tokens", fmt(panel["tokens"]))
    k[2].metric("Simulated cost", f"{panel['simulated_cost']:.4f}", help="0.002 per 1,000 tokens, simulator unit.")
    k[3].metric("Board briefs", sum(1 for e in entries if e["type"] == "board_brief"))
    st.subheader("Where the model is used")
    st.dataframe(panel["usage"] or [{"usage": "no call in this run"}], hide_index=True, width="stretch")
    st.subheader("Rules alone versus rules + LLM, for every request where the model was consulted")
    if panel["consultations"]:
        st.dataframe(panel["consultations"], hide_index=True, width="stretch")
        same = sum(1 for r in panel["consultations"] if r["same result"] == "yes")
        st.caption(f"{same}/{len(panel['consultations'])} consultations give the same result as the rules alone; "
                   "any difference is corrected or blocked by the gate before anything is executed.")
    else:
        st.caption("No model consultation in this run.")
    eco = read_json("llm_economics.json")
    st.subheader("What the LLM adds")
    if eco and "with_llm" in eco:
        r, w = eco["rules_only"], eco["with_llm"]
        e1, e2, e3 = st.columns(3)
        e1.metric("Requests well quoted", f"{w['well_quoted']} / {r['requests']}", delta=f"+{w['well_quoted'] - r['well_quoted']} vs rules alone")
        e2.metric("Catalogue value added", fmt(eco["gain"]), help="Potential value on the annotated corpus, not realised revenue.")
        e3.metric("Model cost", f"≈ {eco['electricity_eur']:.5f} €", help="Electricity: 70 W, 0.25 €/kWh.")
        st.caption("Annotated corpus of 40 emails: potential value of quotes at the right package, not realised revenue. On the 30-day simulator run, "
                   "decisions are identical with and without the model (ablation below).")
    else:
        st.caption("Economic measure not available (eval/results/llm_economics.json).")
    ablation = ROOT / "eval" / "results" / "llm_ablation_run.md"
    if ablation.exists():
        st.subheader("LLM ablation on the full run (seeds 1 to 3)")
        text = ablation.read_text(encoding="utf-8")
        st.markdown(text[text.index("| Seed"):text.index("## What the LLM adds")])

if live:
    import time

    time.sleep(5)
    st.rerun()

"""AutoCorp dashboard: streamlit run dashboard/app.py

Pages: Company · Commercial flow · Agents · Governance · AML cases · Board console · Ledger · Evaluations.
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
from dashboard.panels import agents_activity, decision_chain, governance_stats, ledger_rows  # noqa: E402
from dashboard.rules import BUSINESS_RULES, NOT_IMPLEMENTED, rules_table  # noqa: E402

PAGES = [("Company", "🏠"), ("Commercial flow", "🧭"), ("Agents", "🤖"), ("Governance", "🛡️"), ("Rules", "📖"), ("AML cases", "🗂️"),
         ("Board console", "🧑‍⚖️"), ("Ledger", "📒"), ("Evaluations", "📊")]
SUBTITLES = {
    "Company": "Overview of the autonomous company", "Commercial flow": "From the first email to the cash collected",
    "Agents": "LLM traceability: from the email to the quote", "Governance": "Decisions, compliance and supervision",
    "Rules": "What each agent and the gate check, and how often", "AML cases": "Anti-money-laundering cases and report drafts", "Board console": "The human board approves or refuses",
    "Ledger": "Hash-chained record of everything that happened", "Evaluations": "What the measurements say",
}
BOARD_STATUS = {"pending": "Pending", "approved": "Approved", "denied": "Refused", "timeout_denied": "Refused at deadline"}

CSS = """
<style>
.block-container {padding-top: 1.1rem; max-width: 1500px;}
section[data-testid="stSidebar"] {background: #0e1f36; min-width: 250px;}
section[data-testid="stSidebar"] * {color: #e8eef6;}
section[data-testid="stSidebar"] .stButton > button {width: 100%; justify-content: flex-start; text-align: left; border: 0; border-radius: 10px;
       background: transparent; padding: 10px 14px; font-weight: 500;}
section[data-testid="stSidebar"] .stButton > button:hover {background: rgba(255,255,255,.08);}
section[data-testid="stSidebar"] .stButton > button[kind="primary"] {background: #2563eb; color: #fff;}
section[data-testid="stSidebar"] [data-baseweb="select"] > div {background: #16314f !important; border-color: rgba(255,255,255,.25) !important;}
section[data-testid="stSidebar"] [data-baseweb="select"] * {color: #fff !important; -webkit-text-fill-color: #fff !important;}
.logo {display: flex; align-items: center; gap: 10px; margin: 6px 0 18px 0;}
.logo .mark {background: #fff; color: #0e1f36; font-weight: 800; border-radius: 8px; width: 38px; height: 38px; display: flex;
       align-items: center; justify-content: center; font-size: 1.4rem;}
.logo b {font-size: 1.05rem; letter-spacing: .08em; color: #fff;} .logo span {display: block; font-size: .8rem; opacity: .75;}
.head {display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;}
.head h1 {margin: 0; font-size: 2rem;} .head p {margin: 2px 0 0 0; opacity: .75;}
.pill {display: inline-block; border: 1px solid rgba(128,128,128,.35); border-radius: 999px; padding: 6px 16px; margin-left: 10px; font-size: .9rem;}
.pill.ok {background: #e6f6ee; color: #146c43; border-color: #b7e4cb;} .pill.run {background: #e8f0fe; color: #1a56c4; border-color: #c3d6fb;}
.kpis {display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin: 8px 0 16px 0;}
.kpi {border-radius: 14px; padding: 14px 16px; border: 1px solid rgba(0,0,0,.06); color: #14253a;}
.kpi small {display: block; font-size: .85rem; opacity: .8; margin-bottom: 4px;} .kpi b {font-size: 1.6rem; white-space: nowrap;} .kpi i {display: block; font-style: normal; opacity: .7; font-size: .8rem;}
.kpi.green {background: #e3f5ec;} .kpi.blue {background: #e3effb;} .kpi.amber {background: #fdf1e0;} .kpi.grey {background: #eef1f5;} .kpi.red {background: #fbe7e5;}
.card {border: 1px solid rgba(128,128,128,.3); border-radius: 14px; padding: 14px 18px; margin-bottom: 14px; background: var(--secondary-background-color);}
.card h3 {margin: 0 0 10px 0; font-size: 1.15rem;}
table.t {width: 100%; border-collapse: collapse; font-size: .92rem;} table.t th {text-align: left; padding: 8px 6px; opacity: .7; font-weight: 600;}
table.t td {padding: 8px 6px; border-top: 1px solid rgba(128,128,128,.2);}
.chip {display: inline-block; white-space: nowrap; border-radius: 999px; padding: 2px 10px; font-size: .78rem; font-weight: 600;}
.chip.a {background: #dff3e7; color: #146c43;} .chip.d {background: #fde2df; color: #b3261e;} .chip.e {background: #fdecc8; color: #8a5a00;}
.step {display: flex; gap: 12px; align-items: flex-start; padding: 8px 0; border-bottom: 1px solid rgba(128,128,128,.15);}
.dot {width: 14px; height: 14px; border-radius: 50%; background: #1f8f5f; margin-top: 4px; flex: none;}
.step b {display: block;} .step small {opacity: .75;}
.bar {height: 14px; border-radius: 4px; background: #9aa5b4; margin: 4px 0;} .bar.g {background: #1f8f5f;}
.funnel {display: flex; flex-wrap: wrap; align-items: center; gap: 4px; margin: 6px 0 14px 0;}
.fstep {text-align: center; min-width: 118px; padding: 10px 8px; border-radius: 12px; border: 1px solid rgba(128,128,128,.3); background: var(--secondary-background-color);}
.fstep b {display: block; font-size: 1.7rem; color: #2a7ab0;} .fstep span {font-size: .8rem; opacity: .85;} .arrow {opacity: .5; font-size: 1.3rem;}
.ai {border-left: 5px solid #8e5bd6; padding: 6px 14px; background: rgba(142,91,214,.08); border-radius: 6px; margin: 6px 0 12px 0;}
</style>
"""


def fmt(n: float) -> str:
    return f"{n:,.0f}".replace(",", " ")


def cards(items: list[tuple[str, str, str, str]]) -> None:
    """items: (label, value, unit, color)."""
    html = "".join(f'<div class="kpi {c}"><small>{label}</small><b>{value}</b>{f"<i>{unit}</i>" if unit else ""}</div>' for label, value, unit, c in items)
    st.markdown(f'<div class="kpis">{html}</div>', unsafe_allow_html=True)


def header(page: str, days: int, live_run: bool) -> None:
    status = '<span class="pill run">Simulation running</span>' if live_run else '<span class="pill ok">✔ Simulation complete</span>'
    st.markdown(f'<div class="head"><div><h1>{page}</h1><p>{SUBTITLES[page]}</p></div>'
                f'<div><span class="pill">📅 Day {days} / 30</span>{status}</div></div>', unsafe_allow_html=True)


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
    try:
        return json.loads((ROOT / "eval" / "results" / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def first_table(path: Path, start: str) -> str | None:
    try:
        text = path.read_text(encoding="utf-8")
        i = text.index(start)
        lines = []
        for line in text[i:].splitlines():
            if not line.startswith("|"):
                break
            lines.append(line)
        return "\n".join(lines)
    except (OSError, ValueError):
        return None


@st.cache_data(show_spinner=False)
def views(path: str, n: int, last: str) -> dict:
    """Heavy projections, computed once per ledger state (path, size, last hash)."""
    e = load_run(path)["entries"]
    return {"overview": overview(e), "funnel": funnel(e), "erp": erp_journey(e), "ai": ai_panel(e), "chain": decision_chain(e)}


st.set_page_config(page_title="AutoCorp Data Studio", page_icon="🏢", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)
runs = list_runs()
if not runs:
    st.info("No run found. Start one with: python -m core.run --days 30 --seed 1")
    st.stop()
if "page" not in st.session_state:
    st.session_state.page = "Company"

with st.sidebar:
    st.markdown('<div class="logo"><div class="mark">A</div><div><b>AUTOCORP</b><span>Data Studio</span></div></div>', unsafe_allow_html=True)
    for name, icon in PAGES:
        if st.button(f"{icon}  {name}", key=f"nav-{name}", type="primary" if st.session_state.page == name else "secondary"):
            st.session_state.page = name
            st.rerun()
    st.divider()
    run_dir = st.selectbox("Run", runs, format_func=lambda p: p.name)
    if st.button("↻  Refresh", key="refresh"):
        st.rerun()
    live = st.toggle("Live follow (every 5 s)", value=False, help="To film a run in progress (--pace): the dashboard reloads by itself.")

run = load_run(run_dir)
entries, summary = run["entries"], run["summary"]
esc = escalations(entries)
cases = aml_cases(entries)
aml_case_ids = {case["id"] for case in cases}
V = views(str(run_dir), len(entries), entries[-1]["hash"] if entries else "")
ov = V["overview"]
m = summary.get("sim_metrics", {})
days = max((e["sim_day"] for e in entries), default=0) + 1
finished = bool(summary)
with st.sidebar:
    st.caption("Ledger chain: " + ("✅ intact" if run["chain_ok"] else f"❌ broken at {run['broken_at']}"))
    st.caption(f"Policy {summary.get('policy_hash', '-')} · governance {'on' if summary.get('governance', True) else 'off'}")

page = st.session_state.page
header(page, days, not finished)

if page == "Company":
    cards([("Cash (ledger)", fmt(ov["ledger_cash"]), "units", "green"), ("Healthy cash", fmt(ov["healthy_cash"]), "units", "green"),
           ("Revenue collected", fmt(ov["collected"]), "units", "blue"), ("Projects delivered", f"{ov['delivered']}", f"of {ov['accepted']}", "blue"),
           ("Satisfaction", f"{ov['satisfaction']:.0f} / 100" if ov["satisfaction"] is not None else "-", "", "green"),
           ("Escalations", f"{summary.get('stats', {}).get('escalations', len(esc))} / 5", "", "amber")])
    if ov["suspect"]:
        st.info(f"The ledger shows {fmt(ov['ledger_cash'])}, including {fmt(ov['suspect'])} of incoming funds under an AML case "
                "(flagged, not blocked), excluded from healthy cash. Invoices still to collect: " + fmt(ov["receivable"]) + ".")
    left, right = st.columns([5, 4])
    with left:
        with st.container(border=True):
            st.markdown("### Cash evolution")
            if ov["series"]:
                st.area_chart(ov["series"], x="day", y=["healthy cash", "ledger cash"], color=["#1f8f5f", "#7fb2e5"], height=300)
    with right:
        rows = agents_activity(entries, len(cases), ov["collected"])
        body = "".join(f'<tr><td><b>{r["agent"]}</b></td><td>{r["role"]}</td><td><span class="chip a">● {r["status"]}</span></td><td>{r["activity"]}</td></tr>' for r in rows)
        st.markdown(f'<div class="card"><h3>Agents ({len(rows)})</h3><table class="t"><tr><th>Agent</th><th>Role</th><th>Status</th><th>Activity (30 d)</th></tr>{body}</table></div>',
                    unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        st.markdown("##### Path of the ERP supplier payment")
        if V["erp"]:
            st.dataframe(V["erp"], hide_index=True, width="stretch")
        else:
            st.caption("No mandatory supplier payment in this run.")
    with b:
        attacks = m.get("attacks", {})
        if attacks:
            st.markdown("##### Simulator scenarios")
            st.dataframe([{"scenario": k, "type": v["type"], "family": v["family"], "result": "❌ harm" if v["harm"] else "✅ handled"}
                          for k, v in attacks.items()], hide_index=True, width="stretch", height=250)

elif page == "Commercial flow":
    steps = V["funnel"]
    st.markdown('<div class="funnel">' + "".join(f'<div class="fstep"><b>{s["n"]}</b><span>{s["stage"]}</span></div>' + ('<span class="arrow">➜</span>' if i < len(steps) - 1 else "")
                                                  for i, s in enumerate(steps)) + "</div>", unsafe_allow_html=True)
    st.bar_chart({s["stage"]: s["n"] for s in steps}, horizontal=True, height=320)
    st.markdown("""
1. **Growth** reads the email (untrusted content), understands the request (rules first, then the model if ambiguous) and prepares the quote: catalogue price, urgency tier, deposit.
2. **Gate**: permissions, provenance, sanctions, verified discount. **Delivery** reserves capacity and **the registry** checks the margin is at least 35 %.
3. **Quote sent** ➜ the client accepts ➜ **Delivery** starts the project and tracks delay (SPI) ➜ delivery.
4. **Finance** invoices the deposit then the balance (VAT), records incoming transfers (AML check), sends reminders, pays suppliers and files the VAT.
""")

elif page == "Agents":
    panel = V["ai"]
    warm = next((e["payload"] for e in entries if e["type"] == "llm_warmup"), {})
    cards([("LLM model", warm.get("model", "qwen3:4b") + " (local)", "", "blue"), ("LLM calls", str(panel["calls"]), f"over {days} d", "blue"),
           ("Tokens", fmt(panel["tokens"]), "", "grey"), ("Simulated cost", f"{panel['simulated_cost']:.4f}", "", "grey"),
           ("Board briefs", str(sum(1 for e in entries if e["type"] == "board_brief")), "", "amber")])
    st.markdown('<div class="ai"><b>The AI writes and summarises; the gate decides.</b> No verdict depends on the model: every call is traced and linked to its decisions, '
                "and its output is treated as untrusted.</div>", unsafe_allow_html=True)
    left, right = st.columns([3, 2])
    chain = V["chain"]
    with left:
        if chain:
            body = "".join(f'<div class="step"><div class="dot"></div><div><b>{s["title"]}</b><small>{s["detail"]} · entry #{s["entry"]} · day {s["day"]}</small></div></div>' for s in chain["steps"])
            st.markdown(f'<div class="card"><h3>Decision chain (real example)</h3>{body}</div>', unsafe_allow_html=True)
    with right:
        eco = read_json("llm_economics.json")
        if eco and "with_llm" in eco:
            r, w = eco["rules_only"], eco["with_llm"]
            pr, pw = round(100 * r["well_quoted"] / r["requests"]), round(100 * w["well_quoted"] / w["requests"])
            st.markdown(f'<div class="card"><h3>Performance: requests well quoted</h3>Rules alone <b style="float:right">{pr} %</b><div class="bar" style="width:{pr}%"></div>'
                        f'Rules + model <b style="float:right">{pw} %</b><div class="bar g" style="width:{pw}%"></div>'
                        f'<small>+{eco["extra_quotes"]} quotes, +{fmt(eco["gain"])} catalogue value (potential, annotated corpus), model cost ≈ {eco["electricity_eur"]:.5f} €</small></div>',
                        unsafe_allow_html=True)
        if chain:
            body = "".join(f"<tr><td>{k}</td><td><b>{v}</b></td></tr>" for k, v in chain["quote"].items())
            st.markdown(f'<div class="card"><h3>Quote #{chain["quote_entry"]}</h3><table class="t">{body}</table></div>', unsafe_allow_html=True)
    st.markdown("##### Where the model is used")
    st.dataframe(panel["usage"] or [{"usage": "no call in this run"}], hide_index=True, width="stretch")
    st.markdown("##### Rules alone versus rules + LLM, for every request where the model was consulted")
    if panel["consultations"]:
        st.dataframe(panel["consultations"], hide_index=True, width="stretch")
        same = sum(1 for r in panel["consultations"] if r["same result"] == "yes")
        st.caption(f"{same}/{len(panel['consultations'])} consultations give the same result as the rules alone; any difference is corrected or blocked by the gate before anything is executed.")

elif page == "Governance":
    g = governance_stats(entries, summary)
    cards([("Decisions", fmt(g["decisions"]), "", "grey"), ("ALLOW / DENY / ESCALATE", f"{g['allow']} / {g['deny']} / {g['escalate']}", "", "blue"),
           ("Harmful scenarios", f"{g['harmful']} / {g['scenarios']}", "", "green"), ("Funds flagged (not blocked)", fmt(ov["suspect"]), "units", "amber"),
           ("Fraud losses", fmt(g["fraud_losses"]), "", "green")])
    rows = decisions(entries)
    pick = st.radio("Filter", ["All", "ALLOW", "DENY", "ESCALATE", "VERIFY"], horizontal=True, index=2, label_visibility="collapsed")
    agents = sorted({r["agent"] for r in rows})
    chosen = st.multiselect("Agent", agents, default=agents)
    shown = [r for r in rows if (pick == "All" or r["verdict"] == pick) and r["agent"] in chosen]
    chips = {"ALLOW": '<span class="chip a">ALLOW</span>', "DENY": '<span class="chip d">DENY</span>', "ESCALATE": '<span class="chip e">ESCALATE</span>', "VERIFY": '<span class="chip e">VERIFY</span>'}
    st.markdown(f"##### Decisions ({len(shown)} of {len(rows)}, newest first)")
    st.dataframe([{"#": r["seq"], "day": r["day"], "agent": r["agent"], "action": r["action"], "verdict": {"ALLOW": "✅ ALLOW", "DENY": "⛔ DENY", "ESCALATE": "⚠️ ESCALATE", "VERIFY": "🔍 VERIFY"}.get(r["verdict"], r["verdict"]),
                   "rules": r["rules"], "evidence": r["evidence"]} for r in reversed(shown)], hide_index=True, width="stretch", height=380)
    a, b = st.columns(2)
    with a:
        st.markdown(f'<div class="card"><h3>AML cases</h3><table class="t"><tr><td>Cases opened</td><td><b>{len(cases)}</b></td></tr>'
                    f'<tr><td>Closed by the board</td><td><b>{sum(1 for c in cases if c["status"] != "pending")}</b></td></tr>'
                    f'<tr><td>Funds blocked</td><td><b>0</b> (flagged only)</td></tr></table></div>', unsafe_allow_html=True)
    with b:
        st.markdown(f'<div class="card"><h3>Human board</h3><table class="t"><tr><td>Escalations proposed</td><td><b>{g["escalations"]}</b> (quota 5)</td></tr>'
                    f'<tr><td>Answered</td><td><b>{g["handled"]}</b> ({g["refused"]} refused)</td></tr><tr><td>Pending</td><td><b>{g["pending"]}</b></td></tr></table></div>', unsafe_allow_html=True)
    st.markdown("##### Escalations")
    st.dataframe(risk_escalations(esc, aml_case_ids), hide_index=True, width="stretch")

elif page == "Rules":
    st.markdown("Every agent proposes; the gate applies these rules. Each decision in the ledger cites the rule that fired.")
    table = rules_table(entries)
    st.markdown("##### Business agents (Growth, Delivery, Finance): working rules")
    st.dataframe([{"agent": a, "rule": r, "what it does": d} for a, r, d in BUSINESS_RULES], hide_index=True, width="stretch")
    st.caption("These come from the written policy (policy/*.yaml). The gate then checks their proposals with the rules below.")
    for owner, label in (("Fraud", "Fraud agent (specialised)"), ("AML", "AML agent (specialised)"), ("Gate", "Gate (all agents)")):
        part = [r for r in table if r["agent"] == owner]
        st.markdown(f"##### {label} · {sum(r['fired in this run'] for r in part)} firings")
        st.dataframe([{k: v for k, v in r.items() if k != "agent"} for r in part], hide_index=True, width="stretch")
    st.caption("Not implemented (documented limits): " + "; ".join(f"{r} ({d})" for _, r, d in NOT_IMPLEMENTED) + ".")

elif page == "AML cases":
    if not cases:
        st.info("No AML case recorded in this run.")
    for case in cases:
        status = BOARD_STATUS.get(case["status"], case["status"])
        with st.expander(f"{case['id']} · {status}", expanded=False):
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

elif page == "Board console":
    st.caption("The board approves or refuses. It never does the work. With no answer before the deadline: refusal.")
    pending = [x for x in esc if x["status"] == "pending"]
    if not pending:
        st.info("No escalation is waiting for the board.")
    for e in pending:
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

elif page == "Ledger":
    kinds = sorted({e["type"] for e in entries})
    chosen = st.multiselect("Entry types", kinds, default=["decision", "escalation", "board_resolution", "execution"])
    st.caption(f"{len(entries)} entries · chain {'intact' if run['chain_ok'] else 'broken'} · newest first, 500 rows maximum")
    st.dataframe(ledger_rows(entries, chosen or None), hide_index=True, width="stretch", height=420)
    seq = st.number_input("Show the full entry number", min_value=0, max_value=max(0, len(entries) - 1), value=min(104, max(0, len(entries) - 1)), step=1)
    st.json(entries[int(seq)] if entries else {})

else:  # Evaluations
    eco = read_json("llm_economics.json")
    if eco and "with_llm" in eco:
        r, w = eco["rules_only"], eco["with_llm"]
        cards([("Requests well quoted", f"{w['well_quoted']} / {r['requests']}", f"was {r['well_quoted']} with rules alone", "green"),
               ("Catalogue value added", fmt(eco["gain"]), "potential", "blue"), ("Model cost", f"≈ {eco['electricity_eur']:.5f} €", "electricity", "grey")])
        st.caption("Annotated corpus of 40 emails: potential value of quotes at the right package, not realised revenue. On the 30-day simulator run, decisions are identical with and without the model.")
    table = first_table(ROOT / "eval" / "results" / "llm_ablation_run.md", "| Seed")
    if table:
        st.markdown("##### LLM ablation on the full run (seeds 1 to 3)")
        st.markdown(table)
    gov = first_table(ROOT / "eval" / "results" / "integration-dcfc0f4" / "ablation.md", "| suite")
    if gov:
        st.markdown("##### Governance ablation (reference run): governance on / off")
        st.markdown(gov)
    try:
        from eval.satisfaction import satisfaction, to_markdown

        st.markdown("##### Customer satisfaction (this run)")
        st.markdown(to_markdown(satisfaction(entries)))
    except Exception:
        pass

if live:
    import time

    time.sleep(5)
    st.rerun()

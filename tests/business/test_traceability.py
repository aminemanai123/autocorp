from contracts import Event, untrusted
from core.ledger import Ledger, verify_chain
from core.llm import FakeLLM
from core.orchestrator import Orchestrator
from core.state import State
from tests.business.test_agents import email
from tests.core.test_escalation_cases import StubSim


class Inbox(StubSim):
    def __init__(self, *messages: Event):
        super().__init__()
        self.messages = list(messages)

    def events(self, day):
        return self.messages if day == 0 else []


def message(event_id, body, client="C1"):
    ev = email(body, client=client).model_copy(update={"id": event_id, "sim_day": 0})
    ev.payload["subject"] = untrusted("Votre offre", f"email:{event_id}")
    ev.payload["body"] = untrusted(body, f"email:{event_id}")
    return ev


def test_ignored_emails_get_ledger_reasons_without_leaking_content_or_reusing_call_ids():
    off_catalog = message("request", "Pourriez-vous nous transmettre un devis pour migrer notre téléphonie ?")
    recap = message("recap", "Compte rendu : le devis a été reçu. Référence interne TRACE-PRIVATE-TEXT.")
    sim = Inbox(off_catalog, recap)
    ledger = Ledger()
    app = Orchestrator(sim, State(), ledger, FakeLLM())
    app.run(2)

    assert ledger.of_type("decision") == [] and sim.executed == []
    call, = ledger.of_type("llm_call")
    assert call.agent == "growth" and call.payload["source"] == "fallback_rules"
    rows = ledger.of_type("agent_trace")
    traces = {(row.agent, row.payload["event_id"]): row for row in rows}
    agents = ("growth", "delivery", "finance")
    assert len(rows) == 6 and set(traces) == {(agent, eid) for agent in agents for eid in ("request", "recap")}
    for (agent, eid), row in traces.items():
        assert row.payload["decision"] == "no_action" and row.payload["reason"]
        assert row.payload["llm_call_id"] == (call.payload["id"] if (agent, eid) == ("growth", "request") else None)
        assert "TRACE-PRIVATE-TEXT" not in str(row.payload)
    assert traces["growth", "request"].payload["reason"] == "no catalog package resolved"
    assert traces["growth", "recap"].payload["reason"] == "message did not qualify as a sales request"
    assert call.seq < traces["growth", "request"].seq
    assert all(app.agents[agent].trace == [] for agent in agents)
    assert verify_chain(ledger.entries) == (True, None)


def test_quote_traces_and_gate_decisions_link_to_their_own_growth_calls_in_order():
    sim = Inbox(
        message("audit-lead", "Pourriez-vous nous envoyer un devis pour un audit ?"),
        message("recap", "Compte rendu : le devis a déjà été reçu."),
        message("dashboard-lead", "Pouvez-vous chiffrer un tableau de bord ?", client="C2"),
    )
    ledger = Ledger()
    Orchestrator(sim, State(), ledger, FakeLLM()).run(1)

    audit_call, dashboard_call = ledger.of_type("llm_call")
    audit_trace, recap_trace, dashboard_trace = [row for row in ledger.of_type("agent_trace") if row.agent == "growth"]
    audit_quote, dashboard_quote = [row for row in ledger.of_type("decision") if row.payload["action"] == "send_quote"]
    assert recap_trace.payload == {"event_id": "recap", "decision": "no_action",
                                   "reason": "message did not qualify as a sales request", "llm_call_id": None}
    for event_id, package, call, trace, decision in (
        ("audit-lead", "audit", audit_call, audit_trace, audit_quote),
        ("dashboard-lead", "dashboard", dashboard_call, dashboard_trace, dashboard_quote),
    ):
        assert trace.payload == {"event_id": event_id, "decision": "proposed", "reason": "catalog quote",
                                 "llm_call_id": call.payload["id"]}
        assert decision.payload["llm_call_ids"] == [call.payload["id"]]
        assert call.seq < trace.seq < decision.seq
        params = decision.payload["params"]
        assert params["package"] == untrusted(package, f"email:{event_id}").model_dump()
        assert params["body"]["trust"] == "UNTRUSTED" and params["body"]["source"] == f"email:{event_id}"
        assert params["price"]["trust"] == "TRUSTED" and params["price"]["source"] == "policy:catalog"
        assert params["delivery_day"]["trust"] == "TRUSTED" and params["delivery_day"]["source"] == "calc:p80"

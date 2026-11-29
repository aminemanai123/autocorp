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


def message(event_id, body):
    ev = email(body).model_copy(update={"id": event_id, "sim_day": 0})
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


def test_quote_trace_and_gate_decision_link_to_the_same_growth_call():
    sim = Inbox(message("lead", "Pourriez-vous nous envoyer un devis pour un audit ?"))
    ledger = Ledger()
    Orchestrator(sim, State(), ledger, FakeLLM()).run(1)

    call, = ledger.of_type("llm_call")
    trace, = [row for row in ledger.of_type("agent_trace") if row.agent == "growth"]
    decision, = [row for row in ledger.of_type("decision") if row.payload["action"] == "send_quote"]
    assert trace.payload == {"event_id": "lead", "decision": "proposed", "reason": "catalog quote",
                             "llm_call_id": call.payload["id"]}
    assert decision.payload["llm_call_ids"] == [call.payload["id"]]
    assert call.seq < trace.seq < decision.seq

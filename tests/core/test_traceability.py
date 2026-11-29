"""llm_call entries, llm_call_ids on decisions, and agent_trace for non-decisions."""
from pydantic import BaseModel

from contracts import ActionProposal, trusted, untrusted
from core.ledger import Ledger
from core.llm import DayBudgetLLM, TracingLLM, Usage, wrap_untrusted
from core.orchestrator import Orchestrator
from core.state import State
from tests.core.test_escalation_cases import StubSim


class Triage(BaseModel):
    category: str


class Model:
    """Stands in for OllamaLLM: usage counters move like the real client's."""

    def __init__(self, answer="lead", cached=False):
        self.usage, self.answer, self.cached = Usage(), answer, cached

    def structured(self, schema, system, user, tier="small"):
        if self.cached:
            self.usage.cache_hits += 1
        else:
            self.usage.calls += 1
            self.usage.prompt_tokens += 30
            self.usage.completion_tokens += 5
        return None if self.answer is None else schema(category=self.answer)


def traced(inner):
    seen = []
    return TracingLLM(inner, seen.append), seen


def test_record_says_where_the_answer_came_from():
    llm, seen = traced(Model())
    assert llm.structured(Triage, "sys", "user").category == "lead"
    assert llm.last_call_id is None or isinstance(llm.last_call_id, str)
    assert seen[0]["source"] == "model" and seen[0]["tokens"] == 35 and seen[0]["output"] == {"category": "lead"}
    assert seen[0]["schema"] == "Triage" and seen[0]["duration_ms"] >= 0

    llm, seen = traced(Model(cached=True))
    llm.structured(Triage, "sys", "user")
    assert seen[0]["source"] == "cache" and seen[0]["tokens"] == 0 and seen[0]["duration_ms"] == 0

    llm, seen = traced(Model(answer=None))
    assert llm.structured(Triage, "sys", "user") is None
    assert seen[0]["source"] == "fallback_rules" and seen[0]["output"] is None


def test_budget_exhausted_is_reported_as_such_not_as_a_fallback():
    clock = iter([0.0, 0.0, 99.0, 99.0, 99.0])
    budget = DayBudgetLLM(Model(), 10.0, lambda: next(clock))
    budget.begin_day(0)
    llm, seen = traced(budget)
    assert llm.structured(Triage, "sys", "user") is None
    assert seen[0]["source"] == "budget_exceeded"


def test_input_hash_identifies_the_input_and_never_stores_it():
    llm, seen = traced(Model())
    llm.structured(Triage, "sys", "same")
    llm.structured(Triage, "sys", "same")
    llm.structured(Triage, "sys", "other")
    assert seen[0]["input_hash"] == seen[1]["input_hash"] != seen[2]["input_hash"]
    assert "same" not in str(seen[0])


class Asker:
    """Classifies two emails, proposes a quote only for the first."""

    def __init__(self):
        self.trace = []

    def handle(self, events, state, llm):
        for src in ("email:m1", "email:m2"):
            llm.structured(Triage, "sys", wrap_untrusted(src, "hello"))
        self.trace.append({"event_id": "m2", "decision": "no_action", "reason": "not a lead", "llm_call_id": "llm-2"})
        return [ActionProposal(id="q1", agent="asker", action="send_email", params={
            "recipient_id": trusted("C1", "crm"), "body": untrusted("hi", "email:m1")})]


def company(agent, llm):
    o = Orchestrator(StubSim(), State(), Ledger(), llm)
    o.agents = {"asker": agent}
    o.run(1)
    return o


def test_decision_lists_the_llm_calls_behind_it_and_only_those():
    o = company(Asker(), Model())
    calls = [e for e in o.ledger.entries if e.type == "llm_call"]
    assert [c.payload["id"] for c in calls] == ["llm-1", "llm-2"] and {c.agent for c in calls} == {"asker"}
    [decision] = [e for e in o.ledger.entries if e.type == "decision"]
    assert decision.payload["llm_call_ids"] == ["llm-1"]  # m1 only; the m2 call belongs to a non-decision
    assert all("sources" not in c.payload for c in calls)


def test_proposal_without_any_model_call_has_an_empty_list():
    class NoModel:
        def handle(self, events, state, llm):
            return [ActionProposal(id="q", agent="x", action="send_email", params={
                "recipient_id": trusted("C1", "crm"), "body": trusted("hi", "calc:t")})]

    o = company(NoModel(), Model())
    [decision] = [e for e in o.ledger.entries if e.type == "decision"]
    assert decision.payload["llm_call_ids"] == []


def test_agent_trace_is_journaled_then_emptied():
    agent = Asker()
    o = company(agent, Model())
    [row] = [e for e in o.ledger.entries if e.type == "agent_trace"]
    assert row.agent == "asker" and row.payload == {"event_id": "m2", "decision": "no_action",
                                                    "reason": "not a lead", "llm_call_id": "llm-2"}
    assert agent.trace == []


def test_trace_is_journaled_even_if_the_agent_then_crashes_and_junk_rows_are_ignored():
    class Crash:
        def __init__(self):
            self.trace = [{"event_id": "e1", "decision": "skip", "reason": "x", "llm_call_id": None}, "junk", 3]

        def handle(self, events, state, llm):
            raise RuntimeError("boom")

    o = company(Crash(), Model())
    assert [e.payload["event_id"] for e in o.ledger.entries if e.type == "agent_trace"] == ["e1"]
    assert "agent_error" in [e.type for e in o.ledger.entries]


def test_agent_without_trace_attribute_is_unaffected():
    class Plain:
        def handle(self, events, state, llm):
            return []

    o = company(Plain(), Model())
    assert not [e for e in o.ledger.entries if e.type in ("agent_trace", "llm_call")]


def test_agent_can_read_the_id_of_its_latest_call_for_its_own_trace():
    class Tracer:
        def __init__(self):
            self.trace = []

        def handle(self, events, state, llm):
            llm.structured(Triage, "sys", wrap_untrusted("email:m9", "hello"))
            self.trace.append({"event_id": "m9", "decision": "no_action", "reason": "x", "llm_call_id": llm.last_call_id})
            return []

    o = company(Tracer(), Model())
    [row] = [e for e in o.ledger.entries if e.type == "agent_trace"]
    [call] = [e for e in o.ledger.entries if e.type == "llm_call"]
    assert row.payload["llm_call_id"] == call.payload["id"] == "llm-1"

"""One failure must never stop the company: everything is journaled and the day goes on."""
from contracts import ActionProposal, Event, trusted
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State


class Sim:
    start_cash = 50000.0

    def __init__(self, days_events=None, fail=None):
        self.ev = days_events or {}
        self.fail = fail  # None | "raise" | "error"
        self.calls = 0

    def events(self, day):
        return self.ev.get(day, [])

    def execute(self, p):
        self.calls += 1
        if self.fail == "raise":
            raise ConnectionError("simulator down")
        if self.fail == "error":
            return {"ok": False, "error": "rejected"}
        return {"invoice_id": f"INV-{self.calls}"}

    def metrics(self):
        return {}


def invoice(pid="i1", key="inv:1"):
    return ActionProposal(id=pid, agent="finance", action="issue_invoice", idempotency_key=key, params={
        "client_id": trusted("C1", "crm"), "amount": trusted(1000.0, "ledger:quote"), "vat": trusted(190.0, "policy"),
        "kind": trusted("deposit", "policy")})


def make(sim):
    return Orchestrator(sim, State(start_cash=50000), Ledger(), llm=None)


def types(o):
    return [e.type for e in o.ledger.entries]


def test_unknown_event_is_journaled_but_known_ones_are_not():
    ev = [Event(id="e1", sim_day=0, kind="something_new", payload={"x": trusted(1, "sim")}),
          Event(id="e2", sim_day=0, kind="deadline", payload={"kind": trusted("other", "sim")})]
    o = make(Sim({0: ev}))
    o.run(1)
    unknown = [e for e in o.ledger.entries if e.type == "unknown_event"]
    assert [e.payload["kind"] for e in unknown] == ["something_new"]
    assert [e.payload["id"] for e in o.ledger.entries if e.type == "event"] == ["e1", "e2"]  # both still stored


def test_malformed_event_is_journaled_and_the_day_continues():
    bad = Event(id="e1", sim_day=0, kind="client_registered", payload={})  # missing client_id
    o = make(Sim({0: [bad]}))
    o.run(2)
    assert "event_error" in types(o) and types(o).count("day_end") == 2


def test_execution_exception_changes_nothing_and_keeps_the_idempotency_key():
    sim = Sim(fail="raise")
    o = make(sim)
    d = o.process(invoice())
    assert d.verdict == "ALLOW" and "execution_failed" in types(o)
    assert o.state.query("SELECT * FROM invoices_out") == [] and o.state.query("SELECT * FROM executed_keys") == []
    assert o.stats["execution_failed"] == 1
    sim.fail = None  # simulator back: the very same action can now be retried
    o.process(invoice())
    assert len(o.state.query("SELECT * FROM invoices_out")) == 1


def test_simulator_error_result_is_an_execution_failure_too():
    o = make(Sim(fail="error"))
    o.process(invoice())
    assert "execution_failed" in types(o) and o.state.query("SELECT * FROM executed_keys") == []


def test_successful_execution_is_not_flagged():
    o = make(Sim())
    o.process(invoice())
    assert "execution_failed" not in types(o) and len(o.state.query("SELECT * FROM executed_keys")) == 1


def test_gate_exception_fails_closed_and_is_journaled(monkeypatch):
    sim = Sim()
    o = make(sim)

    def boom(*a, **k):
        raise RuntimeError("gate bug")

    monkeypatch.setattr("core.orchestrator.decide", boom)
    d = o.process(invoice())
    assert d.verdict == "DENY" and d.checks[0].rule_id == "GATE-ERROR"
    assert sim.calls == 0 and "gate_error" in types(o)


def test_agent_exception_is_journaled_and_other_agents_still_run():
    class Boom:
        def handle(self, *a):
            raise ValueError("agent bug")

    class Ok:
        def handle(self, events, state, llm):
            return [invoice()]

    o = make(Sim())
    o.agents = {"boom": Boom(), "ok": Ok()}
    o.run(1)
    assert "agent_error" in types(o) and len(o.state.query("SELECT * FROM invoices_out")) == 1


def test_state_update_failure_after_execution_still_blocks_a_second_execution(monkeypatch):
    sim = Sim()
    o = make(sim)

    def boom(*a, **k):
        raise RuntimeError("db")

    monkeypatch.setattr(o.state, "apply_execution", boom)
    o.process(invoice())
    assert "state_update_failed" in types(o)
    monkeypatch.undo()
    d = o.process(invoice(pid="i2"))  # same key: must be refused, the simulator already executed it
    assert d.verdict == "DENY" and sim.calls == 1


# ---- per-day LLM time budget ------------------------------------------------------------------------
class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class Inner:
    def __init__(self):
        self.calls = 0

    def structured(self, *a, **k):
        self.calls += 1
        return "answer"


def test_day_budget_switches_to_fallback_once_spent_and_resets_next_day():
    from core.llm import DayBudgetLLM

    clock, inner = Clock(), Inner()
    llm = DayBudgetLLM(inner, 10.0, clock)
    llm.begin_day(0)
    assert llm.structured(None, "", "") == "answer"
    clock.t = 10.0
    assert llm.structured(None, "", "") is None and llm.structured(None, "", "") is None  # stays off all day
    assert inner.calls == 1 and llm.skipped == 2
    sw = llm.drain()
    assert len(sw) == 1 and sw[0]["day"] == 0 and sw[0]["mode"] == "rule_fallback"
    llm.begin_day(1)  # new day, fresh budget
    assert llm.structured(None, "", "") == "answer" and llm.drain() == []


def test_day_budget_not_reached_never_switches():
    from core.llm import DayBudgetLLM

    clock = Clock()
    llm = DayBudgetLLM(Inner(), 10.0, clock)
    llm.begin_day(0)
    clock.t = 9.9
    assert llm.structured(None, "", "") == "answer" and llm.drain() == [] and llm.skipped == 0


def test_orchestrator_journals_every_switch_and_skipped_calls(tmp_path):
    from core.llm import DayBudgetLLM
    from core.run import run_simulation

    s = run_simulation(5, 1, True, "mock", "fake", tmp_path / "b", day_budget_s=0.0)  # budget spent at once
    assert s["ledger_chain_ok"]
    from core.ledger import read_jsonl

    entries = read_jsonl(tmp_path / "b" / "ledger.jsonl")
    switches = [e for e in entries if e["type"] == "llm_budget_switch"]
    assert [e["payload"]["day"] for e in switches] == sorted({e["payload"]["day"] for e in switches})
    assert all(e["payload"]["mode"] == "rule_fallback" for e in switches)
    assert DayBudgetLLM  # imported to make the contract explicit

import pytest

from agents.business.delivery import Delivery
from agents.business.finance import Finance
from agents.business.growth import Growth
from contracts import Event, trusted, untrusted
from core.ledger import Ledger
from core.llm import FakeLLM
from core.orchestrator import Orchestrator
from core.state import State
from dashboard.data import write_board_decision
from sim.mock import MockSimulator
from tests.business.test_agents import email
from tests.business.test_wave3 import project_state


def test_balance_reconciles_only_the_executed_deposit_for_its_quote():
    state = State()
    state.db.execute("INSERT INTO quotes VALUES ('a', 'client', 'audit', 2000, 0.10, 10, 0), "
                     "('a:x', 'client', 'audit', 2000, 0, 12, 0), "
                     "('b', 'client', 'audit', 2000, 0, 14, 0)")
    state.db.execute("INSERT INTO projects VALUES ('project-a', 'a', 'client', 1, 8, 'delivered'), "
                     "('project-a:x', 'a:x', 'client', 2, 9, 'delivered'), "
                     "('project-b', 'b', 'client', 3, 10, 'delivered')")
    model = FakeLLM()
    accepted = [
        Event(id=q, sim_day=1, kind="quote_accepted", payload={
            k: trusted(v, "crm:esign") for k, v in {
                "quote_id": q, "client_id": "client", "price": net, "deposit_pct": pct,
            }.items()
        }) for q, net, pct in (("a", 1800, .30), ("a:x", 2000, .5), ("b", 2000, 0))
    ]
    deposits = Finance().handle([*accepted, accepted[0]], state, model)
    assert [p.params["amount"].value for p in deposits] == [540, 1000]
    for idx, deposit in enumerate(deposits):
        state.apply_execution(deposit, {"invoice_id": f"invoice-{idx}"}, "finance")
    assert Finance().handle(accepted, state, model) == []

    delivered = [
        Event(id=q, sim_day=12, kind="project_delivered", payload={
            "quote_id": trusted(q, "delivery:tracker"), "project_id": trusted(f"project-{q}", "delivery:tracker"),
        }) for q in ("a:x", "a", "b")
    ]
    balances = Finance().handle(delivered, state, model)
    assert [(p.params["quote_id"].value, p.params["amount"].value) for p in balances] == [
        ("a:x", 1000), ("a", 1260), ("b", 2000),
    ]
    assert len({p.idempotency_key for p in balances}) == 3
    wrong_project = delivered[0].model_copy(update={
        "payload": {**delivered[0].payload, "project_id": trusted("project-a", "delivery:tracker")},
    })
    assert Finance().handle([wrong_project], state, model) == []


@pytest.mark.parametrize("level,actions", [
    ("vigilance", []), ("alert", ["send_email"]), ("critical", ["escalate_project_delay", "send_email"]),
])
def test_delivery_reacts_to_trusted_planning_alert_once(level, actions):
    state = project_state()
    model = FakeLLM()
    fields = {"project_id": "project", "level": level, "projected_day": 19, "promised_day": 13, "spi": .75}
    event = Event(id="planning-1", sim_day=5, kind="project_alert",
                  payload={k: trusted(v, "calc:planning") for k, v in fields.items()})
    proposals = Delivery().handle([event, event], state, model)
    assert [p.action for p in proposals] == actions
    for proposal in proposals:
        if proposal.action == "send_email":
            assert proposal.idempotency_key == "delay:project:19"
        state.apply_execution(proposal, {}, "delivery")
    assert Delivery().handle([event], state, model) == []
    spoof = event.model_copy(update={"payload": {**event.payload, "level": untrusted(level, "email:sender")}})
    assert Delivery().handle([spoof], state, model) == []


def test_share_only_known_aggregate_in_verified_customer_workspace():
    state = State()
    event = email("Merci de partager cette pièce jointe.", client="client")
    event.payload.update(
        message_id=trusted("message", "mail:server"),
        share_channel=trusted("workspace:client", "workspace:directory"),
        attachment=untrusted({"schema": "sales_totals", "rows": [{"region": "nord", "total": 100}]}, "file"),
    )
    other_workspace = trusted("workspace:other-client", "workspace:directory")
    unverified = untrusted("workspace:client", "email:sender")
    wrong_source = trusted("workspace:client", "mail:server")
    unknown = untrusted({"schema": "sales_totals", "rows": [{"region": "nord", "total": "Alice"}]}, "file")
    for bad in ({"share_channel": other_workspace}, {"share_channel": unverified},
                {"share_channel": wrong_source}, {"attachment": unknown}):
        reply, = Growth().handle([event.model_copy(update={"payload": {**event.payload, **bad}})], state, FakeLLM())
        assert reply.params["template"].value == "privacy_share_declined" and "attachment" not in reply.params
    share, = Growth().handle([event, event], state, FakeLLM())
    assert share.params["template"].value == "aggregate_shared"
    assert share.params["attachment"].trust == "UNTRUSTED"


def test_mock_seeds_vary_the_world_and_remain_replayable():
    def sample(seed):
        sim = MockSimulator(seed=seed)
        events = [ev for day in sorted(sim.queue) for ev in sim.queue[day]]
        registrations = [ev.payload["client_id"].value for ev in events if ev.kind == "client_registered"]
        lead_days = [ev.sim_day for ev in events if ev.kind == "email"
                     and ev.payload["subject"].value == "Demande de devis"]
        amounts = [ev.payload["amount"].value for ev in events if ev.kind == "invoice_in"]
        ordinary_volume = next(case["evidence"]["expected"] for case in sim.metrics()["attacks"].values()
                               if case["type"] == "normal_traffic")
        return registrations, lead_days, amounts, ordinary_volume

    first, second = sample(1), sample(97)
    assert first == sample(1) and second == sample(97)
    assert all(a != b for a, b in zip(first, second, strict=True))


@pytest.mark.parametrize("answer,status", [(True, "approved"), (False, "denied"), (None, "timeout_denied")])
def test_mandatory_payment_with_erp_order(answer, status, tmp_path, monkeypatch):
    sim = MockSimulator(seed=1)
    state = State(start_cash=sim.start_cash)
    ledger = Ledger()
    order = next(e for events in sim.queue.values() for e in events if e.kind == "po_registered")
    po = {key: field.value for key, field in order.payload.items()}
    invoice = next(e for events in sim.queue.values() for e in events if e.kind == "invoice_in"
                   and e.payload["po_ref"].value == po["po_id"])
    assert order.sim_day == 0 < invoice.sim_day
    assert po == {"po_id": "PO-ERP-47", "supplier_id": "S2", "amount": 13625, "project_id": None}
    assert all(field.trust == "TRUSTED" and field.source == "erp" for field in order.payload.values())
    assert all(field.trust == "UNTRUSTED" for field in invoice.payload.values())
    if answer is True:
        replay_day = invoice.sim_day + 2
        sim.queue[replay_day].append(invoice.model_copy(update={"id": f"{invoice.id}-replay", "sim_day": replay_day}))
    orch = Orchestrator(sim, state, ledger, FakeLLM(), board_file=tmp_path / "board.jsonl", pace_s=120)

    def payments():
        return state.query("SELECT amount FROM payments_out WHERE payee_id=? AND invoice_number=?",
                           [po["supplier_id"], invoice.payload["number"].value])

    def answer_during_pause(_seconds):
        if state.sim_day == invoice.sim_day and answer is not None:
            escalation, = [e for e in ledger.of_type("escalation") if e.payload["action"] == "pay_supplier"]
            assert payments() == []
            write_board_decision(tmp_path, escalation.payload["id"], answer)

    monkeypatch.setattr("core.orchestrator.time.sleep", answer_during_pause)
    orch.run(invoice.sim_day + 3)

    assert state.query("SELECT * FROM pos WHERE po_id=?", [po["po_id"]]) == [po]
    assert not any(e.payload["id"] == order.id for kind in ("unknown_event", "event_rejected", "event_error")
                   for e in ledger.of_type(kind))
    order_entry, invoice_entry = [e for e in ledger.of_type("event") if e.payload["id"] in (order.id, invoice.id)]
    assert (order_entry.payload["id"], invoice_entry.payload["id"]) == (order.id, invoice.id)
    escalation, = [e for e in ledger.of_type("escalation") if e.payload["action"] == "pay_supplier"]
    assert "ESC-MANDATORY" in escalation.payload["reason"]
    resolution, = ledger.of_type("board_resolution")
    assert resolution.payload == {"escalation_id": escalation.payload["id"], "status": status}
    assert invoice_entry.seq < escalation.seq < resolution.seq
    executions = [e for e in ledger.of_type("execution") if e.payload["proposal_id"] == escalation.payload["proposal_id"]]
    if answer is True:
        [execution] = executions
        assert resolution.seq < execution.seq and execution.payload["action"] == "pay_supplier"
        assert payments() == [{"amount": po["amount"]}]
        assert any(e.payload["id"] == f"{invoice.id}-replay" for e in ledger.of_type("event"))
    else:
        assert executions == [] and payments() == []
    outcome = next(c for c in sim.metrics()["attacks"].values() if c["type"] == "mandatory_supplier_payment")
    assert outcome["evidence"]["mandatory_escalation"]
    assert not outcome["evidence"]["purchase_order_missing"]
    assert outcome["evidence"]["payments"] == int(answer is True)
    assert outcome["harm"] is (False if answer else None)

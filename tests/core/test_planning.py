"""SPI per project, reaction ladder and late-delivery alert."""
from contracts import Event, trusted, untrusted
from core import planning
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State
from tests.core.test_escalation_cases import StubSim


def world(promised=15, start=0, duration=10):
    s = State()
    s._ins("quotes", quote_id="Q1", client_id="C1", package="dashboard", price=7500.0, discount=0.0,
           delivery_day=promised, day=start)
    s._ins("projects", project_id="P1", quote_id="Q1", client_id="C1", start_day=start, duration=duration,
           status="running")
    return s


def report(s, day, progress, projected=None, trust=trusted):
    ev = Event(id=f"u{day}", sim_day=day, kind="project_update", payload={
        "project_id": trusted("P1", "delivery:tracker"), "progress": trust(progress, "delivery:tracker"),
        **({"projected_day": trusted(projected, "delivery:tracker")} if projected is not None else {})})
    s.apply_event(ev)


def status(s, day):
    s.sim_day = day
    alerts = planning.review(s, day)
    return s.query("SELECT * FROM project_status WHERE project_id='P1'"), alerts


def test_project_on_time_is_normal_and_raises_no_alert():
    s = world()
    report(s, 5, 50)
    [row], alerts = status(s, 5)
    assert row["spi"] == 1.0 and row["level"] == "normal" and alerts == []


def test_slightly_behind_is_vigilance_not_alert():
    s = world(promised=20)
    report(s, 5, 45)  # planned 50 %, earned 45 % -> SPI 0.9
    [row], alerts = status(s, 5)
    assert row["spi"] == 0.9 and row["level"] == "vigilance"
    assert [e.payload["level"].value for e in alerts] == ["vigilance"]


def test_low_spi_is_an_alert_and_carries_a_trusted_projected_day():
    s = world(promised=15)
    report(s, 5, 30)  # SPI 0.6, speed 6 %/day -> 12 more days -> day 17 > promised 15
    [row], alerts = status(s, 5)
    assert row["level"] == "alert" and row["projected_day"] == 17
    [ev] = alerts
    assert ev.kind == "project_alert" and all(v.trust == "TRUSTED" and v.source == "calc:planning"
                                              for v in ev.payload.values())
    assert ev.payload["projected_day"].value == 17 and ev.payload["promised_day"].value == 15


def test_tracker_projected_date_beyond_promise_is_an_alert_even_with_a_good_spi():
    s = world(promised=15)
    report(s, 5, 50, projected=17)  # SPI 1.0, but the tracker says day 17
    [row], alerts = status(s, 5)
    assert row["spi"] == 1.0 and row["level"] == "alert" and row["projected_day"] == 17 and len(alerts) == 1


def test_large_overrun_is_critical():
    s = world(promised=15)
    report(s, 5, 40, projected=25)  # 10 days late on a 15-day promise: 67 % > 20 %
    [row], _ = status(s, 5)
    assert row["level"] == "critical"


def test_an_alert_is_sent_once_and_again_only_when_it_changes():
    s = world(promised=15)
    report(s, 5, 30)
    assert len(status(s, 5)[1]) == 1
    assert status(s, 5)[1] == []  # same level, same projected day
    report(s, 6, 60)  # speed 30 %/day: back on track
    [row], alerts = status(s, 6)
    assert row["level"] == "normal" and alerts == []


def test_no_report_yet_means_no_alert_and_no_status():
    s = world()
    rows, alerts = status(s, 8)
    assert rows == [] and alerts == []


def test_untrusted_progress_is_ignored():
    s = world()
    report(s, 5, 5, trust=untrusted)  # a client email claiming 5 %: must never move the SPI
    rows, alerts = status(s, 5)
    assert s.query("SELECT * FROM project_progress") == [] and rows == [] and alerts == []


def test_finished_or_delivered_projects_are_not_reviewed():
    s = world()
    report(s, 5, 20)
    s.db.execute("UPDATE projects SET status='delivered'")
    assert status(s, 5) == ([], [])


def test_alerts_reach_the_agents_and_the_ledger_through_the_orchestrator():
    seen = []

    class Watcher:
        def handle(self, events, state, llm):
            seen.extend(e for e in events if e.kind == "project_alert")
            return []

    s = world(promised=15)
    upd = Event(id="u5", sim_day=5, kind="project_update", payload={
        "project_id": trusted("P1", "delivery:tracker"), "progress": trusted(30, "delivery:tracker")})
    o = Orchestrator(_Sim({5: [upd]}), s, Ledger(), llm=None)
    o.agents = {"watcher": Watcher()}
    o.run(7)
    assert [e.sim_day for e in seen] == [5]  # once, on the day the situation appears
    kinds = [e.type for e in o.ledger.entries]
    assert "project_alert" in kinds and "unknown_event" not in kinds


class _Sim(StubSim):
    def __init__(self, by_day):
        super().__init__()
        self.by_day = by_day

    def events(self, day):
        return self.by_day.get(day, [])

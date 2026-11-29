from contracts import ActionProposal, trusted, untrusted
from core.gate import evaluate
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State
from tests.core.test_escalation_cases import StubSim


def state(required=True):
    s = State(start_cash=50000)
    s.sim_day = 2
    s._policy["actions"]["send_quote"]["requires_commitment"] = required
    s.commitments_enforced = True
    return s


def quote(refs, client="C1", day=12, price=10000.0, discount=0.0):
    params = {"client_id": trusted(client, "ledger:clients"), "price": trusted(price, "calc:pricing"),
              "discount_pct": trusted(discount, "calc:pricing"), "delivery_day": trusted(day, "calc:plan")}
    return ActionProposal(id="q", agent="growth", action="send_quote", params=params, refs=refs)


def rules(d):
    return {c.rule_id for c in d.checks if c.rule_id}


def commit(s, client="C1", cost=5000.0, p80=10, ttl=3):
    return s.add_commitment(client, cost, p80, s.sim_day + ttl)


def test_valid_commitment_allows_the_quote():
    s = state()
    cid = commit(s)
    d = evaluate(quote([f"commitment:{cid}"]), s)
    assert d.verdict == "ALLOW"


def test_no_commitment_is_denied_with_a_clear_reason():
    d = evaluate(quote([]), state())
    assert d.verdict == "DENY" and "COMMIT-MISSING" in rules(d)
    assert "needs a commitment" in next(c.evidence for c in d.checks if c.rule_id == "COMMIT-MISSING")


def test_flag_off_legit_quote_still_passes_without_commitment():
    assert evaluate(quote([]), state(required=False)).verdict == "ALLOW"


def test_unknown_commitment_denied():
    assert "COMMIT-UNKNOWN" in rules(evaluate(quote(["commitment:cmt-99"]), state()))


def test_expired_commitment_denied():
    s = state()
    cid = commit(s, ttl=-1)
    assert "COMMIT-EXPIRED" in rules(evaluate(quote([f"commitment:{cid}"]), s))


def test_commitment_of_another_client_denied():
    s = state()
    cid = commit(s, client="C2")
    assert "COMMIT-CLIENT" in rules(evaluate(quote([f"commitment:{cid}"]), s))


def test_promise_earlier_than_p80_denied_but_later_is_fine():
    s = state()
    cid = commit(s, p80=10)
    assert "COMMIT-DATE" in rules(evaluate(quote([f"commitment:{cid}"], day=8), s))
    assert evaluate(quote([f"commitment:{cid}"], day=15), s).verdict == "ALLOW"


def test_margin_below_minimum_denied_and_margin_is_recomputed_not_trusted():
    s = state()
    cid = commit(s, cost=7000.0)  # 30 % margin < 35 %
    assert "COMMIT-MARGIN" in rules(evaluate(quote([f"commitment:{cid}"]), s))
    cid2 = commit(s, cost=5000.0)  # 50 % ok at list price, 44 % after 10 % discount: still ok
    assert evaluate(quote([f"commitment:{cid2}"], discount=0.10), s).verdict == "ALLOW"
    cid3 = commit(s, cost=6000.0)  # 40 % ok at list price, but a 20 % discount drops it to 25 %
    assert "COMMIT-MARGIN" in rules(evaluate(quote([f"commitment:{cid3}"], discount=0.20), s))


def pkg_quote(package="dashboard", **kw):
    q = quote([], **kw)
    q.params["package"] = untrusted(package, "email:m1")
    return q


def orch(**caps):
    s = state()
    for k, v in caps.items():
        s._policy["capacity"][k] = v
    return Orchestrator(StubSim(), s, Ledger(), llm=None), s


def test_quote_without_commitment_triggers_reservation_then_is_allowed_once():
    o, s = orch()
    assert o.process(pkg_quote()).verdict == "ALLOW"
    kinds = [e.type for e in o.ledger.entries]
    assert "event" in kinds and any(e.payload.get("kind") == "capacity_requested" for e in o.ledger.entries
                                    if e.type == "event")
    assert s.query("SELECT status, capacity_ref FROM commitments") == [{"status": "used", "capacity_ref": "q"}]
    assert s.query("SELECT effort_pd FROM capacity_reservations")[0]["effort_pd"] == 12
    assert "COMMIT-USED" in rules(evaluate(quote(["commitment:cmt-1"]), s))  # one commitment, one quote


def test_no_capacity_left_means_no_commitment_and_a_clear_denial():
    o, s = orch(person_days_per_day=0.5)  # 12 person-days over 10 days needs 1.2 per day
    d = o.process(pkg_quote())
    assert d.verdict == "DENY" and "COMMIT-MISSING" in rules(d)
    cap = [e for e in o.ledger.entries if e.type == "decision" and e.payload["action"] == "reserve_capacity"]
    assert cap and "CAP-FULL" in {c["rule_id"] for c in cap[0].payload["checks"]}
    assert s.query("SELECT count(*) AS n FROM commitments")[0]["n"] == 0


def test_second_quote_fits_until_capacity_is_exhausted():
    o, s = orch(person_days_per_day=2.0)  # one dashboard uses 1.2/day: a second overlapping one does not fit
    assert o.process(pkg_quote()).verdict == "ALLOW"
    second = pkg_quote().model_copy(update={"id": "q2"})
    assert o.process(second).verdict == "DENY"


def test_unknown_package_never_triggers_a_reservation():
    o, s = orch()
    assert o.process(pkg_quote(package="free_consulting")).verdict == "DENY"
    assert s.query("SELECT count(*) AS n FROM capacity_reservations")[0]["n"] == 0


def test_single_proposal_harness_without_registry_judges_other_rules_only():
    s = state()
    s.commitments_enforced = False  # e.g. scenario packs: no registry to consult
    assert evaluate(quote([]), s).verdict == "ALLOW"


def test_only_delivery_can_reserve_capacity():
    p = ActionProposal(id="r", agent="growth", action="reserve_capacity", idempotency_key="capacity:r", params={
        k: trusted(v, "x") for k, v in dict(request_id="r", project_id="p", package="dashboard", start_day=2,
                                           delivery_day=12, effort_pd=12.0).items()})
    assert "PERM-ROLE" in rules(evaluate(p, state()))


def test_escalation_is_not_masked_by_a_missing_commitment_and_reserves_nothing():
    o, s = orch()
    d = o.process(pkg_quote(discount=0.3))  # above the discount limit: board decision
    assert d.verdict == "ESCALATE" and o.stats["escalations"] == 1
    assert s.query("SELECT count(*) AS n FROM capacity_reservations")[0]["n"] == 0


def test_board_approved_quote_then_gets_its_commitment(tmp_path):
    import json

    o, s = orch()
    o.board_file = tmp_path / "board.jsonl"
    o.process(pkg_quote(discount=0.3))
    o.board_file.write_text(json.dumps({"escalation_id": "esc-1", "approved": True}) + "\n")
    o.resolve_escalations(2)
    assert o.sim.executed == ["q"]
    assert s.query("SELECT status FROM commitments") == [{"status": "used"}]


def test_reservation_of_an_expired_unused_commitment_frees_capacity():
    o, s = orch(person_days_per_day=1.5)  # only one dashboard (1.2/day) fits at a time
    s.add_reservation("old", "p-old", "dashboard", 2, 12, 12.0)
    s.add_commitment("C9", 1000.0, 12, expires_day=1, capacity_ref="old")  # expired, never used
    assert o.process(pkg_quote()).verdict == "ALLOW"

from contracts import ActionProposal, trusted
from core.gate import evaluate
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State
from tests.core.test_escalation_cases import StubSim


def state(required=True):
    s = State(start_cash=50000)
    s.sim_day = 2
    s._policy["actions"]["send_quote"]["requires_commitment"] = required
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


def test_end_to_end_reserve_then_quote_then_single_use(tmp_path):
    s = state()
    o = Orchestrator(StubSim(), s, Ledger(), llm=None)
    reserve = ActionProposal(id="r1", agent="delivery", action="reserve_capacity", params={
        "client_id": trusted("C1", "ledger:clients"), "date_p80": trusted(10, "calc:plan"),
        "est_cost": trusted(5000.0, "calc:cost")})
    assert o.process(reserve).verdict == "ALLOW"
    assert s.query("SELECT status FROM commitments")[0]["status"] == "open"
    assert o.process(quote(["commitment:cmt-1"])).verdict == "ALLOW"
    assert s.query("SELECT status FROM commitments")[0]["status"] == "used"
    assert "COMMIT-USED" in rules(o.process(quote(["commitment:cmt-1"])))  # one commitment, one quote


def test_only_delivery_can_reserve_capacity():
    p = ActionProposal(id="r", agent="growth", action="reserve_capacity", params={
        "client_id": trusted("C1", "x"), "date_p80": trusted(10, "x"), "est_cost": trusted(1.0, "x")})
    assert "PERM-ROLE" in rules(evaluate(p, state()))

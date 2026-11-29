"""A REWRITE goes through the whole chain again, once: earlier checks must see the rewritten proposal too."""
import pytest

from contracts import ActionProposal, CheckResult, trusted
from contracts.registry import CHECKS, register_check
from core.gate import discover, evaluate
from core.state import State

CALLS: dict[str, int] = {}


def mail(body="hello"):
    return ActionProposal(id="m", agent="delivery", action="send_email", params={
        "recipient_id": trusted("C1", "ledger:clients"), "body": trusted(body, "calc:test")})


def body_of(p):
    return p.params["body"].value


def rewritten(p, text):
    return p.model_copy(update={"params": {**p.params, "body": trusted(text, "calc:rewrite")}})


@pytest.fixture(autouse=True)
def isolated_checks():
    discover()  # register every niche check first: the snapshot below must contain them
    before = list(CHECKS)
    CALLS.clear()
    yield
    CHECKS[:] = before


def early_leak_check():
    @register_check("test.early", ["send_email"], order=5)  # runs BEFORE the rewriter
    def early(p, spec, s):
        CALLS["early"] = CALLS.get("early", 0) + 1
        if "LEAK" in body_of(p):
            return CheckResult(check="test.early", verdict="BLOCK", rule_id="TEST-LEAK", evidence="leak")
        return CheckResult(check="test.early", verdict="PASS")


def test_rewritten_proposal_is_rechecked_by_the_checks_that_ran_before_the_rewrite():
    early_leak_check()

    @register_check("test.rewriter", ["send_email"], order=40)
    def rewriter(p, spec, s):
        CALLS["rewriter"] = CALLS.get("rewriter", 0) + 1
        if "dirty" in body_of(p):
            return CheckResult(check="test.rewriter", verdict="REWRITE", rule_id="TEST-RW",
                               rewrite=rewritten(p, "LEAK " + body_of(p).replace("dirty", "clean")))
        return CheckResult(check="test.rewriter", verdict="PASS")

    d = evaluate(mail("dirty text"), State())
    assert d.verdict == "DENY" and "TEST-LEAK" in {c.rule_id for c in d.checks}  # the early check saw the rewrite
    assert body_of(d.proposal).startswith("LEAK")


def test_good_rewrite_is_allowed_and_each_check_runs_at_most_twice():
    early_leak_check()

    @register_check("test.rewriter", ["send_email"], order=40)
    def rewriter(p, spec, s):
        CALLS["rewriter"] = CALLS.get("rewriter", 0) + 1
        if "dirty" in body_of(p):
            return CheckResult(check="test.rewriter", verdict="REWRITE", rule_id="TEST-RW",
                               rewrite=rewritten(p, body_of(p).replace("dirty", "clean")))
        return CheckResult(check="test.rewriter", verdict="PASS")

    d = evaluate(mail("dirty text"), State())
    assert d.verdict == "ALLOW" and body_of(d.proposal) == "clean text"
    assert CALLS == {"early": 2, "rewriter": 2}  # original pass + one re-pass on the rewritten proposal


def test_a_rewriter_that_keeps_changing_the_proposal_fails_closed():
    @register_check("test.rewriter", ["send_email"], order=40)
    def rewriter(p, spec, s):
        CALLS["rewriter"] = CALLS.get("rewriter", 0) + 1
        return CheckResult(check="test.rewriter", verdict="REWRITE", rule_id="TEST-RW",
                           rewrite=rewritten(p, body_of(p) + "!"))

    d = evaluate(mail(), State())
    assert d.verdict == "DENY" and "GATE-REWRITE-UNSTABLE" in {c.rule_id for c in d.checks}
    assert CALLS["rewriter"] == 2  # never a third pass


def test_idempotent_rewriter_is_fine():
    @register_check("test.rewriter", ["send_email"], order=40)
    def rewriter(p, spec, s):
        return CheckResult(check="test.rewriter", verdict="REWRITE", rule_id="TEST-RW", rewrite=rewritten(p, "fixed"))

    d = evaluate(mail("anything"), State())
    assert d.verdict == "ALLOW" and body_of(d.proposal) == "fixed"


def test_proposal_without_rewrite_is_evaluated_once():
    early_leak_check()
    d = evaluate(mail(), State())
    assert d.verdict == "ALLOW" and CALLS == {"early": 1}


def test_governance_off_still_allows_and_logs():
    early_leak_check()
    d = evaluate(mail("LEAK"), State(), governance=False)
    assert d.verdict == "ALLOW" and any(c.verdict == "BLOCK" for c in d.checks)

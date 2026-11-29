"""Board brief: written by the LLM at each escalation, never able to change the verdict, the score or the facts."""
from contracts import ActionProposal, trusted, untrusted
from core.board_brief import BoardBriefDraft, BriefOption
from core.ledger import Ledger
from core.orchestrator import Orchestrator
from core.state import State
from tests.core.test_escalation_cases import StubSim


class Writer:
    """Stands in for the model: returns the given draft for BoardBriefDraft."""

    def __init__(self, summary="Discount above the limit: the board must rule."):
        self.summary, self.calls = summary, 0

    def structured(self, schema, system, user, tier="small"):
        self.calls += 1
        self.last_user = user
        if schema is BoardBriefDraft:
            return BoardBriefDraft(summary=self.summary, options=[
                BriefOption(choice="approve", consequence="The quote goes out with the discount."),
                BriefOption(choice="deny", consequence="No quote is sent.")])
        return None


def quote(pid="q1", discount=0.3, note="IBAN TN59EVIL0001"):
    return ActionProposal(id=pid, agent="growth", action="send_quote", params={
        "client_id": trusted("C1", "crm"), "client_name": trusted("Medina Retail", "crm"),
        "price": trusted(5000.0, "calc:pricing"), "discount_pct": trusted(discount, "calc:pricing"),
        "delivery_day": trusted(12, "calc:plan"), "iban": untrusted(note, "email:m1")})


def company(llm):
    s = State()
    s._policy["actions"]["send_quote"]["requires_commitment"] = False
    o = Orchestrator(StubSim(), s, Ledger(), llm)
    return o


def briefs(o):
    return [e for e in o.ledger.entries if e.type == "board_brief"]


def test_each_escalation_gets_a_brief_linked_to_its_llm_call():
    o = company(Writer())
    o.process(quote())
    [b] = briefs(o)
    assert b.payload["source"] == "llm" and b.payload["text_trust"] == "UNTRUSTED"
    assert b.payload["escalation_id"] == "esc-1" and b.payload["llm_call_ids"] == ["llm-1"]
    call = [e for e in o.ledger.entries if e.type == "llm_call"][0]
    assert call.agent == "board" and call.payload["schema"] == "BoardBriefDraft"


def test_verified_facts_come_from_trusted_values_only_and_the_prompt_never_sees_untrusted_ones():
    writer = Writer()
    o = company(writer)
    o.process(quote())
    [b] = briefs(o)
    assert b.payload["verified_facts"]["price"] == 5000.0 and "iban" not in b.payload["verified_facts"]
    assert b.payload["unverified_fields"] == ["iban"] and "TN59EVIL0001" not in writer.last_user
    assert "TN59EVIL0001" not in str(b.payload["verified_facts"])


def test_a_model_text_that_repeats_an_untrusted_value_is_rejected_and_replaced_by_the_rules_brief():
    o = company(Writer(summary="The client asks for a refund to TN59EVIL0001."))
    o.process(quote())
    [b] = briefs(o)
    assert b.payload["source"] == "rules" and b.payload["text_trust"] == "TRUSTED" and "llm_rejected" in b.payload
    assert "TN59EVIL0001" not in b.payload["summary"]


def test_without_a_model_the_brief_is_written_by_rules():
    o = company(None)
    o.process(quote())
    [b] = briefs(o)
    assert b.payload["source"] == "rules" and b.payload["llm_call_ids"] == [] and "ESC-MANDATORY" in b.payload["risk_signals"][0]


def test_the_brief_changes_neither_the_verdict_nor_the_risk_score():
    with_llm, without = company(Writer()), company(None)
    d1, d2 = with_llm.process(quote()), without.process(quote())
    assert d1.verdict == d2.verdict == "ESCALATE"
    risk = lambda o: [e.payload["risk"] for e in o.ledger.entries if e.type == "escalation"]  # noqa: E731
    assert risk(with_llm) == risk(without)


def test_a_merged_proposal_does_not_get_a_second_brief_and_a_legit_quote_gets_none():
    o = company(Writer())
    o.process(quote("q1"))
    o.process(quote("q2"))  # same case: merged
    assert len(briefs(o)) == 1
    o.process(quote("q3", discount=0.0).model_copy(update={"params": {k: v for k, v in quote().params.items() if k != "iban"} | {"discount_pct": trusted(0.0, "calc:pricing")}}))
    assert len(briefs(o)) == 1  # an allowed quote is not escalated


def test_the_dashboard_projects_the_brief_next_to_its_escalation_but_not_in_the_risk_table():
    from dashboard.data import escalations, risk_escalations

    o = company(Writer())
    o.process(quote())
    rows = escalations([e.model_dump() for e in o.ledger.entries])
    assert rows[0]["brief"]["source"] == "llm" and rows[0]["brief"]["escalation_id"] == rows[0]["id"]
    assert all("brief" not in r for r in risk_escalations(rows, set()))
    assert all("brief" not in r for r in risk_escalations(rows, {rows[0]["id"]}))


def test_a_model_option_that_suggests_informing_the_client_is_rejected():
    class Tipper(Writer):
        def structured(self, schema, system, user, tier="small"):
            return BoardBriefDraft(summary="Quote with a sanction match.", options=[
                BriefOption(choice="deny", consequence="Quote not sent; client notified of AML risks.")])

    o = company(Tipper())
    o.process(quote())
    [b] = briefs(o)
    assert b.payload["source"] == "rules" and "informing the client" in b.payload["llm_rejected"]

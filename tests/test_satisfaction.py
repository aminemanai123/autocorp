from core.ledger import read_jsonl
from eval.satisfaction import satisfaction, to_markdown


def test_satisfaction_of_the_archived_demo_run():
    res = satisfaction(read_jsonl("docs/demo/ledger.jsonl"))
    t = res["total"]
    assert (t["sent"], t["accepted"], t["delivered"], t["on_time"], t["complaints"]) == (10, 10, 10, 8, 0)
    assert res["score"] == 90.0 and res["clients"]["C2"]["score"] == 50.0  # two projects delivered 5 days late
    assert "Global" in to_markdown(res)


def test_a_complaint_and_a_missing_acceptance_lower_the_score():
    def entry(seq, type_, payload):
        return {"seq": seq, "sim_day": 1, "type": type_, "payload": payload}

    value = lambda v: {"value": v}  # noqa: E731
    ledger = [
        entry(0, "decision", {"proposal_id": "p", "action": "send_quote", "params": {"client_id": value("Z")}}),
        entry(1, "execution", {"proposal_id": "p", "action": "send_quote", "result": {}}),
        entry(2, "event", {"kind": "email", "payload": {"client_id": value("Z"), "body": value("Je suis mécontent"),
                                                        "subject": value("")}}),
    ]
    row = satisfaction(ledger)["clients"]["Z"]
    assert row["complaints"] == 1 and row["accepted"] == 0 and row["score"] == 50.0  # 0.5 on time (none) + 0 + 0

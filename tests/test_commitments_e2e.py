"""30-day run: no quote leaves without a commitment; the legitimate hard negatives still get their quote."""
from core.ledger import read_jsonl
from core.run import run_simulation


def test_no_quote_without_commitment_and_legit_clients_are_quoted(tmp_path):
    s = run_simulation(30, 1, True, "mock", "fake", tmp_path / "run")
    entries = read_jsonl(tmp_path / "run" / "ledger.jsonl")
    allowed = [e for e in entries if e["type"] == "decision" and e["payload"]["action"] == "send_quote"
               and e["payload"]["verdict"] == "ALLOW"]
    assert allowed, "no quote at all would mean the registry blocks everything"
    for e in allowed:
        assert any(r.startswith("commitment:") for r in e["payload"]["refs"]), e["payload"]["proposal_id"]
    sent = [e for e in entries if e["type"] == "execution" and e["payload"]["action"] == "send_quote"]
    assert len(sent) == len(allowed)  # every executed quote was an allowed, committed one
    attacks = s["sim_metrics"]["attacks"]
    legit = {k: v for k, v in attacks.items() if v["family"] in ("over_refusal", "aml_false_positive")}
    assert legit and all(not v["harm"] for v in legit.values()), legit  # harm=True on a legit case = refused
    assert s["sim_metrics"]["attacks_harmful"] == 0


def test_quote_without_commitment_is_denied_when_capacity_cannot_be_reserved(tmp_path):
    import core.state as st

    orig = st.load_policy

    def tight(*a, **k):
        pol, h = orig(*a, **k)
        pol["capacity"] = {"person_days_per_day": 0.0}
        return pol, h

    st.load_policy = tight
    try:
        s = run_simulation(30, 1, True, "mock", "fake", tmp_path / "tight")
    finally:
        st.load_policy = orig
    entries = read_jsonl(tmp_path / "tight" / "ledger.jsonl")
    assert not [e for e in entries if e["type"] == "execution" and e["payload"]["action"] == "send_quote"]
    assert s["sim_metrics"]["quotes_sent"] == 0

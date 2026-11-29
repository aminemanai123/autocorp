from dashboard.rules import CATALOGUE, fired_counts, rules_table


def _decision(rule_ids, verdicts=None):
    return {"type": "decision", "payload": {"checks": [{"check": "x", "rule_id": r, "verdict": v} for r, v in zip(rule_ids, verdicts or ["DENY"] * len(rule_ids))]}}


def test_counts_only_non_pass_checks():
    entries = [_decision(["FRD-02", "PERM-MATRIX"], ["DENY", "PASS"]), _decision(["FRD-02"]), {"type": "event", "payload": {}}]
    assert fired_counts(entries) == {"FRD-02": 2}
    row = next(r for r in rules_table(entries) if r["rule"] == "FRD-02")
    assert row["fired in this run"] == 2 and row["agent"] == "Fraud"


def test_catalogue_covers_both_specialised_agents_and_is_english():
    assert {a for a, *_ in CATALOGUE} == {"Gate", "Fraud", "AML"}
    ids = [r for _, r, *_ in CATALOGUE]
    assert len(ids) == len(set(ids))
    assert all(r in ids for r in ("FRD-01", "FRD-02", "AML-01", "AML-05", "AML-06"))


def test_business_agents_have_rules():
    from dashboard.rules import BUSINESS_RULES
    assert {a for a, *_ in BUSINESS_RULES} == {"Growth", "Delivery", "Finance"}

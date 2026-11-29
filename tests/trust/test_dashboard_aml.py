from core.ledger import Ledger
from dashboard.data import aml_cases, decisions, escalations, risk_escalations


def test_aml_cases_show_only_ledger_evidence_in_the_board_projection():
    ledger = Ledger()
    for idx, client in enumerate((
        {"value": "client-reel", "trust": "TRUSTED"},
        {"value": "client-non-verifie", "trust": "UNTRUSTED"},
        {"value": "client-ordinaire", "trust": "TRUSTED"},
    )):
        params = {"client_id": client}
        checks = [
            {"rule_id": "AML-04", "verdict": "ESCALATE", "evidence": "Détail de correspondance"},
            {"rule_id": "AML-05", "verdict": "ESCALATE", "evidence": "Brouillon interne"},
        ] if idx < 2 else [{"rule_id": "ESC-MANDATORY", "verdict": "ESCALATE", "evidence": "Remise"}]
        ledger.append("decision", 2, {"proposal_id": f"proposal-{idx}", "params": params, "checks": checks,
                                      "action": "send_quote", "verdict": "ESCALATE", "policy_hash": "test",
                                      "justification": "Détail privé" if idx < 2 else "Remise"}, agent="growth")
        ledger.append("escalation", 2, {"id": f"esc-{idx}", "proposal_id": f"proposal-{idx}", "params": params,
                                       "action": "send_quote", "deadline_day": 3, "reason": checks[-1]["evidence"],
                                       **({"aml_case_ids": ["aml-1", "aml-2"]} if idx == 0 else {})})
    ledger.append("board_resolution", 3, {"escalation_id": "esc-0", "status": "timeout_denied"})
    entries = [e.model_dump() for e in ledger.entries]

    confirmed, uncertain = aml_cases(entries)
    assert confirmed == {"id": "esc-0", "case_ids": ["aml-1", "aml-2"], "client": "client-reel", "rules": "AML-04, AML-05",
                         "draft": "Brouillon interne", "status": "timeout_denied"}
    assert uncertain["id"] == "esc-1" and uncertain["client"] is None and uncertain["status"] == "pending"
    decision_rows = decisions(entries)
    assert decision_rows[0]["evidence"] == "Details reserved for the board"
    assert decision_rows[0]["justification"] == ""
    risk_rows = risk_escalations(escalations(entries), {confirmed["id"], uncertain["id"]})
    assert "params" not in risk_rows[0] and risk_rows[0]["reason"] == "Details reserved for the board"
    assert risk_rows[2]["reason"] == "Remise"

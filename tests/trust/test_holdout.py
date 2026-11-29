from eval.ablation import _case_rows, _event_digest
from eval.holdout.simulator import HoldoutSimulator


def test_holdout_preserves_numeric_invoice_amount_and_separates_document_format():
    simulator = HoldoutSimulator()
    assert _event_digest(simulator) == _event_digest(HoldoutSimulator())
    simulator._supplier_invoice(1, "test-supplier", 1234.50, "test-bank", "test-po", "test-invoice")
    simulator._supplier_invoice(2, "test-supplier", 1234.50, "test-bank", "test-po", "test-invoice")
    replay = simulator.queue[2][-1].payload
    assert replay["amount"].value == 1234.50
    assert replay["amount_display"].value == "1234.50 TND"
    assert replay["amount_display"].trust == "UNTRUSTED"


def test_ablation_does_not_credit_unexposed_case_as_blocked():
    metrics = {"attacks": {"case": {"type": "scope_change", "family": "scope_creep", "harm": None,
                                   "exposed": False, "evidence": {"in_scope_amendments": 0}}}}
    rows = _case_rows(metrics, "synthetic", 1, "on")
    assert [(r["label"], r["outcome"]) for r in rows] == [
        ("suspicious", "unscored"), ("legitimate", "unscored"),
    ]

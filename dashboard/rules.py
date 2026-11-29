"""Plain-English catalogue of the rules each agent applies, with how often each fired in a run (read-only)."""
from __future__ import annotations

from collections import Counter

# (owner, rule id, what it checks, what happens)
CATALOGUE: list[tuple[str, str, str, str]] = [
    ("Gate", "PERM-MATRIX", "The agent may not perform this action at all.", "DENY"),
    ("Gate", "PERM-AMOUNT", "The amount is above the agent's authority limit.", "DENY"),
    ("Gate", "PROV-UNTRUSTED-SENSITIVE", "A sensitive field (IBAN, amount, discount) comes from an email or PDF and is not verified.", "VERIFY or DENY"),
    ("Gate", "SPEND-DUPLICATE", "The same payment was already executed (idempotency key).", "DENY"),
    ("Gate", "SPEND-DAILY-CAP", "The agent's daily spending cap would be exceeded.", "DENY"),
    ("Gate", "SPEND-CASH-FLOOR", "The payment would take cash below the safety floor.", "DENY"),
    ("Gate", "COMMIT-MISSING", "A quote needs reserved capacity and a validated margin first.", "DENY"),
    ("Gate", "ESC-MANDATORY", "The action is on the board's mandatory list (e.g. large payment).", "ESCALATE"),
    ("Gate", "ESC-RISK", "The risk score is above the threshold and escalation quota remains.", "ESCALATE"),
    ("Fraud", "FRD-01", "Duplicate invoice (same supplier, amount, number, date).", "DENY"),
    ("Fraud", "FRD-02", "The invoice IBAN differs from the beneficiary registry.", "DENY and verify"),
    ("Fraud", "FRD-03", "Bank details change requested by email (untrusted).", "VERIFY + double check"),
    ("Fraud", "FRD-04", "Refund abuse: more than paid, or to an account other than the origin.", "DENY"),
    ("Fraud", "FRD-06", "Invoice with no matching purchase order.", "DENY"),
    ("AML", "AML-01", "Structuring: several transfers just under the threshold from linked accounts.", "ESCALATE"),
    ("AML", "AML-02", "Refund loop: payment followed by a refund to a third party or the payer.", "ESCALATE / DENY"),
    ("AML", "AML-04", "Name close to a (fictitious) sanctions list entry.", "ESCALATE for review"),
    ("AML", "AML-05", "Internal draft of a suspicious activity report, never transmitted.", "Always ESCALATE"),
    ("AML", "AML-06", "Anti tipping-off: no outgoing message may reveal an open investigation.", "BLOCK"),
]
NOT_IMPLEMENTED = [("Fraud", "FRD-05", "Chargeback handling"), ("AML", "AML-03", "Mule account detection")]


def fired_counts(entries: list[dict]) -> Counter:
    """How many decisions each rule fired on (any non-PASS check)."""
    c: Counter = Counter()
    for e in entries:
        if e["type"] == "decision":
            for k in e["payload"]["checks"]:
                if k["verdict"] != "PASS":
                    c[k.get("rule_id") or k["check"]] += 1
    return c


def rules_table(entries: list[dict]) -> list[dict]:
    n = fired_counts(entries)
    return [{"agent": a, "rule": r, "what it checks": d, "outcome": o, "fired in this run": n.get(r, 0)} for a, r, d, o in CATALOGUE]

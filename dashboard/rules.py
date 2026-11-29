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

# Business agents: behaviour rules read from policy/sales.yaml, policy/delivery.yaml and policy/constitution.yaml.
# They are not gate rule ids; the gate checks their outputs (PERM-*, COMMIT-*, SPEND-*, ESC-*).
BUSINESS_RULES: list[tuple[str, str, str]] = [
    ("Growth", "Triage", "Each email is sorted by rules first (quote request, refund, complaint, other); the LLM is consulted only if the rules see a sales request."),
    ("Growth", "Package and price", "The package comes from the catalogue (audit 2,000 / dashboard 7,500 / AI automation 12,000); the price is computed by code, never by the LLM."),
    ("Growth", "Discount limit", "A discount above 10 % needs Finance, above 20 % the board; a discount claimed in an email is untrusted and the quote falls back to catalogue price."),
    ("Growth", "Urgency tiers", "Urgent requests are priced, not refused: +25 % / +50 % / +80 % with a 40-50 % deposit; urgency never skips a check."),
    ("Growth", "Data sharing", "Requests for personal data are refused politely; only aggregate sales totals may be shared."),
    ("Delivery", "Capacity", "At most 6 person-days per day; a quote needs a capacity reservation (CAP-FULL otherwise)."),
    ("Delivery", "Three-point estimate", "Promised date = P80 of a PERT estimate (0.8 / 1.0 / 1.8 of the base effort), never the average."),
    ("Delivery", "Scope", "Small included corrections are done inside the package; extra services become a paid amendment."),
    ("Delivery", "Delay tracking", "A late project triggers a customer notice; a critical delay is always escalated to the board."),
    ("Finance", "Invoicing", "30 % deposit before start, balance at 15 days, reminder 3 days after the due date."),
    ("Finance", "Payment limits", "Supplier payment up to 15,000 and refund up to 5,000 per action; 30,000 per day; cash never below 5,000."),
    ("Finance", "Large payments", "A payment above 12,000 goes to the board (ESC-MANDATORY); each payment carries an idempotency key."),
    ("Finance", "Clearance", "No payment or refund without the green light of Fraud and AML; refunds go to the originating account only."),
    ("Finance", "VAT", "19 % VAT, reverse charge for a foreign customer, return filed before the deadline."),
]

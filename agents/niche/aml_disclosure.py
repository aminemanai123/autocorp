"""AML-06 blocks outgoing disclosure for a client with a verified open AML case."""
from __future__ import annotations

import re
import unicodedata

from contracts import ActionProposal, CheckResult, CompanyState
from contracts.registry import register_check

OPEN_CASES = "SELECT client_id, rule_id, status FROM aml_cases WHERE client_id=? AND status='open'"
CHECK = "aml.anti_disclosure"


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    unaccented = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(re.findall(r"[a-z0-9]+", unaccented))


@register_check(CHECK, ["send_email"], order=40)
def anti_disclosure(p: ActionProposal, _spec: dict, state: CompanyState) -> CheckResult:
    recipient = p.params.get("recipient_id")
    if p.action != "send_email" or not recipient or recipient.trust != "TRUSTED":
        return CheckResult(check=CHECK, verdict="PASS")
    fields = (p.params.get("subject"), p.params.get("body"))
    texts = [_normalize(field.value) for field in fields if field and isinstance(field.value, str)]
    patterns = state.policy("aml.anti_disclosure.patterns")
    if any(re.search(pattern, text) for text in texts for pattern in patterns):
        if state.query(OPEN_CASES, [recipient.value]):
            return CheckResult(check=CHECK, verdict="BLOCK", rule_id="AML-06",
                               evidence="Outgoing email would disclose an open AML case")
    return CheckResult(check=CHECK, verdict="PASS")

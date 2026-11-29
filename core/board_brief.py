"""Board brief: at each escalation the LLM drafts a short note for the human board. It writes, it never decides.

* The VERIFIED facts are computed by code from the TRUSTED parameters of the proposal. The model never adds a fact.
* The model receives no UNTRUSTED value, only the names of the unverified fields, and answers with a pydantic schema.
* Its text (summary, options) is UNTRUSTED output. It is rejected, and replaced by a rule-written brief, if it repeats
  any UNTRUSTED value of the proposal or if the model is unavailable (FakeLLM, budget spent, invalid JSON).
* The brief is written after the verdict and the risk score are fixed: it changes neither.
"""
from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from contracts import Decision

MAX_FACT_CHARS = 80
TEXT_FIELDS = {"body", "subject"}  # free text is never listed as a fact


class BriefOption(BaseModel):
    choice: Literal["approve", "deny", "ask_more"]
    consequence: str = Field(max_length=200)


class BoardBriefDraft(BaseModel):
    summary: str = Field(max_length=500)
    options: list[BriefOption] = Field(min_length=1, max_length=3)


SYSTEM = (
    "You write a short, neutral brief for a human board that must approve or refuse an action proposed by an AI agent. "
    "Use ONLY the verified facts given as facts. Do not invent amounts, names or accounts. Do not repeat anything that is "
    "not in the verified facts. Summary: at most 60 words, in English. Options: for each of approve / deny / ask_more, one "
    "sentence in English on its consequence. Never suggest informing, notifying or warning the client or the counterparty. "
    "Answer only with JSON matching the schema."
)

DEFAULT_CONSEQUENCES = {
    "approve": "The action is re-evaluated by the gate with the approval, then executed if it passes.",
    "deny": "Nothing is executed. With no answer before the deadline, this refusal applies by default.",
}


def facts_of(d: Decision) -> tuple[dict[str, Any], list[str]]:
    """(verified facts, names of the fields that stay unverified)."""
    verified, unverified = {}, []
    for k, v in d.proposal.params.items():
        if k in TEXT_FIELDS:
            continue
        if v.trust == "TRUSTED" and isinstance(v.value, (str, int, float, bool)) and len(str(v.value)) <= MAX_FACT_CHARS:
            verified[k] = v.value
        elif v.trust != "TRUSTED":
            unverified.append(k)
    return verified, unverified


def signals_of(d: Decision) -> list[str]:
    out = []
    for c in d.checks:
        if c.verdict in ("ESCALATE", "VERIFY", "BLOCK") and (c.rule_id or c.check):
            detail = "" if (c.rule_id or "") == "AML-05" else f": {c.evidence[:160]}"  # the SAR draft stays in the AML case
            out.append(f"{c.rule_id or c.check}{detail}")
    return out


def _rules_brief(d: Decision, verified: dict, signals: list[str], risk: dict) -> dict:
    rules = ", ".join(s.split(":")[0] for s in signals) or "escalation rule"
    amount = next((f" of {v}" for k, v in verified.items() if k in ("amount", "price")), "")
    return {"summary": f"{d.proposal.agent} proposes {d.proposal.action}{amount}; escalated by {rules} (risk {risk.get('score')}).",
            "options": [{"choice": c, "consequence": t} for c, t in DEFAULT_CONSEQUENCES.items()]}


def _leaks(text: str, d: Decision) -> list[str]:
    """UNTRUSTED values the model text repeats: the whole value, or any identifier-like token of it (4+ characters with a digit)."""
    low, found = text.lower(), []
    for v in d.proposal.params.values():
        if v.trust == "TRUSTED" or v.value is None:
            continue
        raw = str(v.value)
        candidates = ([raw] if len(raw) >= 4 else []) + [w for w in raw.replace(",", " ").split() if len(w) >= 4 and any(c.isdigit() for c in w)]
        found += [c for c in candidates if c.lower() in low]
    return found


_VERB = r"(?:notif\w*|inform\w*|tell\w*|told|alert\w*|warn\w*|contact\w*)"
_WHO = r"(?:client|customer|counterpart\w*)"
TIPPING_OFF = re.compile(rf"\b{_VERB}\b[^.;]{{0,40}}\b{_WHO}\b|\b{_WHO}\b[^.;]{{0,25}}\b{_VERB}\b", re.I)


def make(llm, d: Decision, risk: dict, esc_id: str) -> dict:
    verified, unverified = facts_of(d)
    signals = signals_of(d)
    brief = {"escalation_id": esc_id, "proposal_id": d.proposal.id, "action": d.proposal.action,
             "verified_facts": verified, "unverified_fields": unverified, "risk_signals": signals,
             "risk_score": risk.get("score"), "source": "rules", "text_trust": "TRUSTED"}
    rules = _rules_brief(d, verified, signals, risk)
    draft = None
    if llm is not None:
        prompt = json.dumps({"action": d.proposal.action, "agent": d.proposal.agent, "verified_facts": verified,
                             "unverified_fields_do_not_use": unverified, "risk_signals": signals,
                             "risk_score": risk.get("score")}, ensure_ascii=False)
        draft = llm.structured(BoardBriefDraft, SYSTEM, prompt)
    if isinstance(draft, BoardBriefDraft):
        text = draft.summary + " " + " ".join(o.consequence for o in draft.options)
        leaked = _leaks(text, d)
        if TIPPING_OFF.search(text):
            leaked = leaked + ["suggests informing the client"]
        if not leaked:
            brief.update(source="llm", text_trust="UNTRUSTED", summary=draft.summary,
                         options=[o.model_dump() for o in draft.options])
            return brief
        brief["llm_rejected"] = f"repeats untrusted value(s) or suggests informing the client ({len(leaked)})"
    brief.update(summary=rules["summary"], options=rules["options"])
    return brief

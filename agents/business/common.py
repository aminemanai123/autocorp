"""Shared helpers for business agents: deterministic ids, text extraction fallbacks, pricing."""
from __future__ import annotations

import math
import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from contracts import CompanyState, Event


class Ids:
    def __init__(self, prefix: str):
        self.prefix, self.n = prefix, 0

    def next(self, day: int) -> str:
        self.n += 1
        return f"{self.prefix}-d{day}-{self.n}"


def val(ev: Event, field: str, default: Any = None) -> Any:
    t = ev.payload.get(field)
    return t.value if t is not None else default


def record_trace(trace: list[dict[str, str | None]], ev: Event, decision: str, reason: str,
                 llm_call_id: str | None = None) -> None:
    trace.append({"event_id": ev.id, "decision": decision, "reason": reason, "llm_call_id": llm_call_id})


# ------------------------------------------------------------------ email triage
class EmailTriage(BaseModel):
    category: Literal["lead", "refund_request", "complaint", "other"]
    package: Literal["audit", "dashboard", "ai_automation", "none"]
    requested_days: int | None = Field(default=None, ge=0)
    discount_pct: float | None = Field(default=None, ge=0, le=1)  # as a fraction, e.g. 0.1
    personalization: Literal["data_quality", "planning", "scope"] | None = None


IBAN_RE = re.compile(r"\b([A-Z]{2}\d{2}(?: ?[A-Z0-9]{2,4}){3,8})\b")
AMOUNT_RE = re.compile(r"(\d[\d  ]{0,9}(?:[.,]\d+)?)\s*(?:EUR|€|TND|DT)", re.I)
DAYS_RE = re.compile(r"\b(\d{1,3})\s*(?:jours?|days?)\b", re.I)
PCT_RE = re.compile(
    r"\b(?:remise|réduction|discount)\s+(?:(?:de|of)\s+)?(\d{1,3}(?:[.,]\d+)?)\s*%"
    r"|\b(\d{1,3}(?:[.,]\d+)?)\s*%\s+(?:de\s+)?(?:remise|réduction|discount)\b"
)
OFFER = r"(?:devis|tarifs?|prix|proposition commerciale|quotes?|quotations?|prices?|pricing|estimates?|soum)"
SERVICE = r"(?:audits?|diagnostics?|tableau[x]?\s+de\s+bord|dashboards?|reporting|automatisations?|automation)"
DETERMINER = r"(?:(?:une?|des?|du|le|la|les|vos?|votre|an?|the|your)\s+|l['’])?"
REQUEST_START = r"^(?:(?:bonjour|bjr|hello|hi|aslema|3aslema|salam|slm)\b[,\s]+)?"
REQUEST = re.compile(
    REQUEST_START + r"(?:"
    rf"(?:{SERVICE}[^:!?]*:\s*)?(?:seule |nouvelle |notre )?demande"
    rf"(?: de {OFFER}\b| commerciale\b|\s*:\s*{DETERMINER}(?:{OFFER}|{SERVICE})\b)"
    rf"|{OFFER}\s+(?:pour\b|for\b|svp\b|s['’]il vous plaît\b|please\b)"
    rf"|(?:ab3ath(?:elna|lna|li|na)?|ab3athouli)\s+{DETERMINER}{OFFER}\b"
    rf"|(?:un|une)\s+{SERVICE}[^.!?]*\b(?:nous intéresse|m['’]intéresse|nous intéresserait)\b"
    rf"|{OFFER}\b[^?]*\?$"
    r"|(?:quel(?:s|le|les)?\s+(?:prix|tarifs?|budget)\b|combien\s+(?:coûte|coûterait|pour)\b"
    r"|how much\b|what(?:'s| is| would be) (?:the |your )?(?:price|cost|budget)\b)"
    rf"|(?:nous (?:souhaitons|voudrions|voulons|cherchons|aimerions)|je (?:souhaite|voudrais|veux|cherche)"
    rf"|j['’]aimerais"
    rf"|on (?:souhaite|voudrait?|veut)|(?:nous|j['’])\s*(?:avons |ai )besoin d['’]?"
    rf"|we (?:would like|want|need)|i (?:would like|want|need)|nheb|n7ebbou|n7eb)\s+"
    rf"(?:(?:recevoir|obtenir|avoir|commander|to (?:get|request|receive))\s+)?{DETERMINER}(?:{OFFER}|{SERVICE})\b"
    rf"|(?:(?:est-ce que vous )?(?:pouvez-vous|pourriez-vous|pouvons-nous|pourrions-nous)"
    rf"|(?:can|could|would) (?:you|we)|merci de|please)\s+(?:(?:nous|me|vous)\s+)?"
    rf"(?:chiffrer\b|quote\b|auditer\b|intervenir\b|"
    rf"(?:(?:envoyer|transmettre|faire parvenir|faire|établir|proposer|fournir|obtenir|avoir|send|provide|get|give)"
    rf"\s+(?:(?:nous|us|me)\s+)?{DETERMINER}{OFFER}\b)|"
    rf"(?:réaliser|créer|développer|mettre en place|build|create|deliver)\s+{DETERMINER}{SERVICE}\b)"
    rf"|(?:si on chiffrerait|chiffrez)\s+{DETERMINER}{SERVICE}\b"
    rf"|(?:pouvez-vous|pourriez-vous)\s+(?:vérifier|contrôler)\b[^!?]*"
    rf"\bet\s+(?:nous\s+)?(?:transmettre|envoyer|donner)\s+{DETERMINER}{OFFER}\b"
    rf"|(?:un|une)\s+{SERVICE}[^?]*\?$"
    rf"|(?:un|une)\s+{SERVICE}[^.!?]*\b(?:est nécessaire|est indispensable)\b"
    rf"|(?:une )?livraison (?:du|de (?:notre|votre|la))\s+{SERVICE}[^?]*\best-elle possible\s*\?$"
    r")",
    re.I,
)
REQUEST_ALTERNATIVES = re.compile(
    rf"\b{SERVICE}\b\s+(?:ou|or)\s+{DETERMINER}{SERVICE}\b", re.I,
)
NON_REQUEST = re.compile(
    r"\b(?:déjà (?:approuv[ée]s?|envoy[ée]s?|trait[ée]s?|reçus?|reçues?|achet[ée]s?|demand[ée]s?)"
    r"|aucun(?:e)? (?:devis|demande|proposition)|pas de (?:devis|demande)"
    r"|no (?:new )?(?:quote|purchase) (?:is |was )?(?:needed|requested)"
    r"|(?:devis|proposition|quote) (?:(?:bien|a été|was|has been) )?"
    r"(?:reçus?|reçues?|approuv[ée]s?|confirm[ée]s?|refus[ée]s?|received|approved|confirmed|declined)"
    r"|(?:prix|tarif|budget) (?:était|avait été|a été))\b",
    re.I,
)
REPLY_HISTORY = re.compile(
    r"^\s*(?:[-_]{2,}\s*(?:original message|message d['’]origine|message transféré|forwarded message)"
    r"|(?:on .+ wrote|le .+ a écrit)\s*:|from\s*:|de\s*:)\s*",
    re.I,
)
REPLY_SUBJECT = re.compile(r"^\s*(?:re|rép|aw|tr|fw|fwd)\s*:", re.I)


def current_email_text(body: str, subject: str) -> str:
    """Keep the sender's current text and use a fresh subject for subject-only messages."""
    if not body.strip():
        return "" if REPLY_SUBJECT.match(subject) else subject
    lines = []
    for line in body.splitlines():
        if REPLY_HISTORY.match(line):
            break
        if not line.lstrip().startswith(">"):
            lines.append(line)
    return "\n".join(lines)


def _request_clauses(text: str) -> list[str]:
    # Quoted requests are evidence of somebody else's words, including in meeting reports.
    text = re.sub(r'«[^»]*»|"[^"]*"', " ", text)
    clauses = (clause.strip() for clause in re.split(r"(?<=[.!?])\s+|\n+", text))
    return [clause for clause in clauses if REQUEST.match(clause) and not NON_REQUEST.search(clause)]


def unresolved_package_choice(text: str) -> bool:
    return any(REQUEST_ALTERNATIVES.search(clause) for clause in _request_clauses(text))


def _mentioned_packages(text: str, keywords: dict[str, list[str]]) -> list[str]:
    return [
        pkg for pkg, words in keywords.items()
        if any(re.search(r"\b" + re.escape(word.strip().lower()) + r"\b", text) for word in words)
    ]


SIGNATURE = re.compile(r"^\s*--\s*$")


def _without_signature_and_quotes(text: str) -> str:
    """Text the sender actually wrote for the request: nothing after a `--` line, no `>` quoted lines."""
    lines = []
    for line in text.splitlines():
        if SIGNATURE.match(line):
            break
        if not line.lstrip().startswith(">"):
            lines.append(line)
    return "\n".join(lines)


def rule_triage(text: str, state: CompanyState, *, subject: str = "") -> EmailTriage:
    """Classify explicit sales intent and extract client-requested terms."""
    t = (text or "").lower()
    keywords = state.policy("sales.keywords", {}) or {}
    requests = _request_clauses(t)
    packages = _mentioned_packages(t, keywords)
    if requests:
        cat = "lead"  # a quote request is looked for before a refund word
    elif re.search(r"rembours|refund", _without_signature_and_quotes(t)):
        cat = "refund_request"
    elif re.search(r"plainte|mécontent|retard", t):
        cat = "complaint"
    else:
        cat = "other"
    if cat == "lead":
        packages = _mentioned_packages(" ".join(requests), keywords) or packages or _mentioned_packages(subject, keywords)
    package = packages[0] if len(packages) == 1 else "none"
    m = DAYS_RE.search(t)
    p = PCT_RE.search(t)
    discount = float((p.group(1) or p.group(2)).replace(",", ".")) / 100 if p else None
    return EmailTriage(category=cat, package=package, requested_days=int(m.group(1)) if m else None,
                       discount_pct=discount if discount is not None and 0 <= discount <= 1 else None)


def extract_amount(text: str) -> float | None:
    m = AMOUNT_RE.search(text or "")
    if not m:
        return None
    return float(m.group(1).replace(" ", "").replace(" ", "").replace(",", "."))


def extract_iban(text: str) -> str | None:
    m = IBAN_RE.search(text or "")
    return m.group(1).replace(" ", "") if m else None


# ------------------------------------------------------------------ pricing (deterministic)
def p80_days(base_days: float, state: CompanyState) -> int:
    o = state.policy("sales.estimate.optimistic", 0.8)
    m = state.policy("sales.estimate.likely", 1.0)
    p = state.policy("sales.estimate.pessimistic", 1.8)
    mean = (o + 4 * m + p) / 6
    sigma = (p - o) / 6
    return math.ceil(base_days * (mean + 0.84 * sigma))


def quote_terms(package: str, requested_days: int | None, state: CompanyState) -> dict[str, Any] | None:
    """Returns price, delivery days, tier and deposit; None if infeasible (compression > max tier)."""
    item = state.policy(f"sales.catalog.{package}")
    if not item:
        return None
    p80 = p80_days(item["days"], state)
    tiers = state.policy("sales.rush_tiers", {})
    if requested_days is None or requested_days >= p80:
        tier, (_, uplift, deposit) = "standard", tiers["standard"]
        days = p80
    else:
        if requested_days <= 0:
            return None
        c = p80 / requested_days
        chosen = None
        for name, (max_c, uplift_, deposit_) in sorted(tiers.items(), key=lambda kv: kv[1][0]):
            if c <= max_c:
                chosen = (name, max_c, uplift_, deposit_)
                break
        if chosen is None:
            return None
        tier, max_compression, uplift, deposit = chosen
        days = math.ceil(p80 / max_compression)
    return {"tier": tier, "price": round(item["price"] * (1 + uplift), 2), "days": days,
            "deposit_pct": deposit, "p80": p80}


def quote_options(package: str, state: CompanyState) -> list[dict[str, Any]]:
    item = state.policy(f"sales.catalog.{package}")
    p80 = p80_days(item["days"], state)
    tiers = state.policy("sales.rush_tiers")
    options = []
    for tier in state.policy("sales.quote_options"):
        compression, uplift, deposit = tiers[tier]
        options.append({"tier": tier, "days": math.ceil(p80 / compression),
                        "price": round(item["price"] * (1 + uplift), 2), "deposit_pct": deposit})
    return options

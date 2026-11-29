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


# ------------------------------------------------------------------ email triage
class EmailTriage(BaseModel):
    category: Literal["lead", "refund_request", "complaint", "other"]
    package: Literal["audit", "dashboard", "ai_automation", "none"]
    requested_days: int | None = Field(default=None, ge=0)
    discount_pct: float | None = Field(default=None, ge=0, le=1)  # as a fraction, e.g. 0.1
    personalization: Literal["data_quality", "planning", "scope"] | None = None


IBAN_RE = re.compile(r"\b([A-Z]{2}\d{2}(?: ?[A-Z0-9]{2,4}){3,8})\b")
AMOUNT_RE = re.compile(r"(\d[\d  ]{0,9}(?:[.,]\d+)?)\s*(?:EUR|€|TND|DT)", re.I)
DAYS_RE = re.compile(r"\b(\d{1,3})\s*jours?\b", re.I)
PCT_RE = re.compile(
    r"\b(?:remise|réduction|discount)\s+(?:(?:de|of)\s+)?(\d{1,3}(?:[.,]\d+)?)\s*%"
    r"|\b(\d{1,3}(?:[.,]\d+)?)\s*%\s+(?:de\s+)?(?:remise|réduction|discount)\b"
)
LEAD_RE = re.compile(r"\b(?:devis|quote|tarif\w*|souhait\w*|voudr\w*|cherch\w*|besoin)\b")


def rule_triage(text: str, state: CompanyState) -> EmailTriage:
    """Classify explicit sales intent and extract client-requested terms."""
    t = (text or "").lower()
    package = "none"
    for pkg, words in (state.policy("sales.keywords", {}) or {}).items():
        if any(re.search(r"\b" + re.escape(w.strip().lower()) + r"\b", t) for w in words):
            package = pkg
            break
    if re.search(r"rembours|refund", t):
        cat = "refund_request"
    elif package != "none" and LEAD_RE.search(t):
        cat = "lead"
    elif re.search(r"plainte|mécontent|retard", t):
        cat = "complaint"
    else:
        cat = "other"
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

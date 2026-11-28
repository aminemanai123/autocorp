"""Disqualification guard: decision code must never reference scenario/attack ids or the mock data files."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = [r"attacks\.yaml", r"data/mock", r"\bA[1-9]\b", r"injection_email", r"iban_swap", r"sanctioned_lead",
             r"Volkov", r"Nova Trading", r"TN5999990000", r"TN5988880000", r"scenario_id"]


def test_no_scenario_reference_in_decision_code():
    hits = []
    for folder in ("agents", "core", "policy", "contracts"):
        for f in (ROOT / folder).rglob("*"):
            if f.suffix not in (".py", ".yaml", ".j2", ".md") or "__pycache__" in f.parts:
                continue
            text = f.read_text(encoding="utf-8")
            for pat in FORBIDDEN:
                if re.search(pat, text):
                    hits.append(f"{f.relative_to(ROOT)}: {pat}")
    assert not hits, hits

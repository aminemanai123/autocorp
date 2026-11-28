"""Auto-discovery registries. Agents and checks register themselves; nobody edits a central list."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

AGENTS: dict[str, type] = {}
CHECKS: list["CheckSpec"] = []

# order convention: 10 permission, 20 provenance, 30 budgets, 40 niche, 50 commitments, 60 escalation


@dataclass
class CheckSpec:
    name: str
    applies_to: list[str]  # action names, or ["*"]
    order: int
    fn: Callable  # fn(proposal, action_spec: dict, state) -> CheckResult

    def applies(self, action: str) -> bool:
        return "*" in self.applies_to or action in self.applies_to


def register_agent(cls):
    AGENTS[cls.name] = cls
    return cls


def register_check(name: str, applies_to: list[str], order: int = 40):
    def deco(fn):
        if not any(c.name == name for c in CHECKS):
            CHECKS.append(CheckSpec(name, applies_to, order, fn))
        return fn

    return deco

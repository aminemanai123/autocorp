"""Interface every simulator adapter must implement (mock or the organizers' real simulator)."""
from __future__ import annotations

from typing import Any, Protocol

from contracts import ActionProposal, Decision, Event


class Simulator(Protocol):
    start_cash: float

    def events(self, day: int) -> list[Event]: ...

    def execute(self, proposal: ActionProposal) -> dict[str, Any]: ...

    def observe(self, decision: Decision) -> None:  # optional: scoring hook, ignored by real sims
        ...

    def metrics(self) -> dict[str, Any]: ...

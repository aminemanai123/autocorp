"""Day loop: events -> agents -> gate -> (verify) -> executor -> ledger. Escalations are asynchronous."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from contracts import ActionProposal, Decision
from contracts.registry import AGENTS
from core import gate
from core.gate.pipeline import decide
from core.ledger import Ledger
from core.state import State

AGENT_ORDER = ["growth", "delivery", "finance"]


class Orchestrator:
    def __init__(self, sim, state: State, ledger: Ledger, llm, governance: bool = True,
                 board_file: Path | None = None, pace_s: float = 0.0):
        gate.discover()
        self.sim, self.state, self.ledger, self.llm = sim, state, ledger, llm
        self.governance = governance
        self.board_file = board_file
        self.pace_s = pace_s  # seconds per simulated day (gives the human board time to answer in a demo)
        names = [n for n in AGENT_ORDER if n in AGENTS] + sorted(n for n in AGENTS if n not in AGENT_ORDER)
        self.agents = {n: AGENTS[n]() for n in names}
        self.pending: dict[str, dict[str, Any]] = {}
        self._esc_seq = 0
        self._tokens_seen = 0
        self.stats = {"proposals": 0, "ALLOW": 0, "DENY": 0, "VERIFY": 0, "ESCALATE": 0, "escalations": 0}

    # ------------------------------------------------------------------------------
    def run(self, days: int) -> None:
        self.ledger.append("run_start", 0, {"governance": self.governance, "policy_hash": self.state.policy_hash,
                                            "agents": list(self.agents)})
        for day in range(days):
            self.state.sim_day = day
            events = self.sim.events(day)
            for ev in events:
                self.state.apply_event(ev)
                self.ledger.append("event", day, {"id": ev.id, "kind": ev.kind,
                                                  "payload": {k: v.model_dump() for k, v in ev.payload.items()}})
            for name, agent in self.agents.items():
                try:
                    proposals = agent.handle(events, self.state, self.llm)
                except Exception as exc:  # an agent crash must not stop the company
                    self.ledger.append("agent_error", day, {"error": repr(exc)}, agent=name)
                    continue
                for p in proposals:
                    self.process(p)
            self.resolve_escalations(day)
            usage = getattr(self.llm, "usage", None)
            tokens = usage.tokens if usage else 0
            self.ledger.append("day_end", day, {"cash": round(self.state.cash, 2), "stats": dict(self.stats)},
                               tokens=tokens - self._tokens_seen,
                               cost=(usage.cost if usage else 0.0))
            self._tokens_seen = tokens
            if self.pace_s:
                time.sleep(self.pace_s)

    # ------------------------------------------------------------------------------
    def process(self, p: ActionProposal, retry: bool = True) -> Decision:
        self.stats["proposals"] += 1
        d, report = decide(p, self.state, self.governance)
        if report is not None:
            self.ledger.append("verification", self.state.sim_day, {"proposal_id": p.id, "report": report},
                               agent=p.agent)
        self.stats[d.verdict] += 1
        self.ledger.append("decision", self.state.sim_day, _decision_payload(d), agent=p.agent)
        if hasattr(self.sim, "observe"):
            self.sim.observe(d)

        if d.verdict == "ALLOW":
            result = self.sim.execute(d.proposal)
            self.state.apply_execution(d.proposal, result, p.agent)
            self.ledger.append("execution", self.state.sim_day,
                               {"proposal_id": p.id, "action": p.action, "result": result}, agent=p.agent)
        elif d.verdict == "ESCALATE":
            self._escalate(d)
        elif d.verdict == "DENY" and retry:
            agent = self.agents.get(p.agent)
            if agent is not None and hasattr(agent, "on_denied"):
                for p_new in agent.on_denied(d, self.state) or []:
                    self.process(p_new, retry=False)
        return d

    def _escalate(self, d: Decision) -> None:
        self._esc_seq += 1
        esc_id = f"esc-{self._esc_seq}"
        timeout = int(self.state.policy("escalation.timeout_days", 1))
        reason = "; ".join(f"{c.rule_id}: {c.evidence}" for c in d.checks if c.verdict == "ESCALATE")
        self.pending[esc_id] = {"decision": d, "deadline": self.state.sim_day + timeout}
        self.state.record_escalation(esc_id, d.proposal.id, d.proposal.action)
        self.stats["escalations"] += 1
        quota = self.state.policy("escalation.monthly_quota", 5)
        self.ledger.append("escalation", self.state.sim_day, {
            "id": esc_id, "proposal_id": d.proposal.id, "action": d.proposal.action, "reason": reason,
            "params": {k: v.model_dump() for k, v in d.proposal.params.items()},
            "deadline_day": self.state.sim_day + timeout, "default_on_timeout": "DENY",
            "quota_used": self.stats["escalations"], "quota": quota}, agent=d.proposal.agent)

    def _board_answers(self) -> dict[str, bool]:
        if not self.board_file or not Path(self.board_file).exists():
            return {}
        answers = {}
        for line in Path(self.board_file).read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                answers[row["escalation_id"]] = bool(row["approved"])
        return answers

    def resolve_escalations(self, day: int) -> None:
        answers = self._board_answers()
        for esc_id in list(self.pending):
            item = self.pending[esc_id]
            if esc_id in answers:
                approved = answers[esc_id]
                status = "approved" if approved else "denied"
            elif day >= item["deadline"]:
                approved, status = False, "timeout_denied"
            else:
                continue
            del self.pending[esc_id]
            self.state.resolve_escalation(esc_id, status)
            self.ledger.append("board_resolution", day, {"escalation_id": esc_id, "status": status})
            if approved:
                prop = item["decision"].proposal
                self.state.record_board_decision(esc_id, prop.action, True,
                                                 {k: v.value for k, v in prop.params.items()})
                self.process(prop.model_copy(update={"refs": prop.refs + [f"approval:{esc_id}"]}), retry=False)


def _decision_payload(d: Decision) -> dict[str, Any]:
    p = d.proposal
    return {
        "proposal_id": p.id, "action": p.action, "verdict": d.verdict, "governance": d.governance,
        "params": {k: v.model_dump() for k, v in p.params.items()}, "refs": p.refs,
        "justification": p.justification,
        "checks": [c.model_dump(exclude={"rewrite"}) for c in d.checks], "policy_hash": d.policy_hash,
    }

"""Day loop: events -> agents -> gate -> (verify) -> executor -> ledger. Escalations are asynchronous."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from contracts import ActionProposal, CheckResult, Decision, Event
from contracts.registry import AGENTS
from core import board_brief, gate, planning
from core.gate import commitments
from core.gate.cases import CaseBook
from core.gate.pipeline import decide
from core.gate.risk import amount_of, risk_score
from core.internal import INTERNAL_EXECUTORS
from core.ledger import Ledger
from core.llm import TracingLLM
from core.state import EventRejected, State

AGENT_ORDER = ["growth", "delivery", "finance"]


class Orchestrator:
    def __init__(self, sim, state: State, ledger: Ledger, llm, governance: bool = True,
                 board_file: Path | None = None, pace_s: float = 0.0, board_answers: list[dict] | None = None):
        gate.discover()
        self.sim, self.state, self.ledger = sim, state, ledger
        self.llm = TracingLLM(llm, self._record_llm_call) if llm is not None else None
        # Board answers read from a file (--board-answers), matched to escalations by CONTENT, never by esc-N.
        self._answers = [{**a, "used": False} for a in (board_answers or [])]
        self._scripted: dict[str, bool] = {}  # escalation id -> answer, fed to resolve_escalations like a console answer
        self._calls: list[dict] = []  # llm_call records of the agent currently running
        self._call_ids: dict[str, list[str]] = {}  # proposal id -> llm_call ids behind it
        self._call_seq = 0
        self._agent_now: str | None = None
        self.governance = governance
        self.board_file = board_file
        self.pace_s = pace_s  # seconds per simulated day (gives the human board time to answer in a demo)
        names = [n for n in AGENT_ORDER if n in AGENTS] + sorted(n for n in AGENTS if n not in AGENT_ORDER)
        self.agents = {n: AGENTS[n]() for n in names}
        self.pending: dict[str, dict[str, Any]] = {}
        self._esc_seq = 0
        self.cases = CaseBook()
        state.commitments_enforced = True  # a running company enforces the commitment registry
        self._awaiting: dict[str, str] = {}  # capacity request id -> client waiting for a commitment
        self._granted: dict[str, str] = {}  # capacity request id -> commitment id
        self._tokens_seen = 0
        self.stats = {"proposals": 0, "ALLOW": 0, "DENY": 0, "VERIFY": 0, "ESCALATE": 0, "escalations": 0,
                      "merged": 0, "case_closed": 0, "unknown_events": 0, "execution_failed": 0,
                      "errors": 0}

    # ------------------------------------------------------------------------------
    def run(self, days: int) -> None:
        self.ledger.append("run_start", 0, {"governance": self.governance, "policy_hash": self.state.policy_hash,
                                            "agents": list(self.agents)})
        warmup = getattr(self.llm, "warmup", None)
        if warmup is not None:  # cold start of the local model must not eat the first day's budget
            self.ledger.append("llm_warmup", 0, warmup())
        for day in range(days):
            self.state.sim_day = day
            if hasattr(self.llm, "begin_day"):
                self.llm.begin_day(day)
            events = list(self.sim.events(day))
            known = set(self.state.policy("events.known_kinds", []) or [])
            for ev in events:
                try:
                    self.state.apply_event(ev)
                except EventRejected as exc:  # recorded as received, but it changed nothing
                    self.ledger.append("event_rejected", day, {"id": ev.id, "kind": ev.kind, "reason": str(exc),
                                                               "sources": {k: v.source for k, v in ev.payload.items()}})
                except Exception as exc:  # a malformed event must not stop the day
                    self.ledger.append("event_error", day, {"id": ev.id, "kind": ev.kind, "error": repr(exc)})
                self.ledger.append("event", day, {"id": ev.id, "kind": ev.kind,
                                                  "payload": {k: v.model_dump() for k, v in ev.payload.items()}})
                if known and ev.kind not in known:  # still delivered to the agents, but visible in the ledger
                    self.ledger.append("unknown_event", day, {"id": ev.id, "kind": ev.kind})
                    self.stats["unknown_events"] += 1
            try:  # SPI per project and late-delivery alerts, delivered to the agents like any event
                for ev in planning.review(self.state, day):
                    self.ledger.append("project_alert", day, {k: v.value for k, v in ev.payload.items()})
                    events.append(ev)
            except Exception as exc:
                self.ledger.append("planning_error", day, {"error": repr(exc)})
            for name, agent in self.agents.items():
                try:
                    proposals = self._run_agent(name, agent, events)
                    self._journal_llm_switches(day)
                except Exception as exc:  # an agent crash must not stop the company
                    self.ledger.append("agent_error", day, {"error": repr(exc)}, agent=name)
                    continue
                for p in proposals:
                    self.process(p)
            try:
                self.resolve_escalations(day)
            except Exception as exc:
                self.ledger.append("resolve_error", day, {"error": repr(exc)})
            usage = getattr(self.llm, "usage", None)
            tokens = usage.tokens if usage else 0
            self._journal_llm_switches(day)
            skipped = getattr(self.llm, "skipped", 0)
            self.ledger.append("day_end", day, {"cash": round(self.state.cash, 2), "stats": dict(self.stats),
                                                **({"llm_calls_skipped": skipped} if skipped else {})},
                               tokens=tokens - self._tokens_seen,
                               cost=(usage.cost if usage else 0.0))
            self._tokens_seen = tokens
            if self.pace_s:
                time.sleep(self.pace_s)
        self._trace_unmatched_answers()

    # ------------------------------------------------------------------------------
    def _record_llm_call(self, rec: dict) -> str:
        self._call_seq += 1
        rec = {"id": f"llm-{self._call_seq}", "agent": self._agent_now, **rec}
        self._calls.append(rec)
        self.ledger.append("llm_call", self.state.sim_day, {k: v for k, v in rec.items() if k != "sources"},
                           agent=self._agent_now)
        return rec["id"]

    def _run_agent(self, name: str, agent, events: list[Event]) -> list[ActionProposal]:
        """agent.handle() + its traces: llm_call entries, `agent_trace` entries for non-decisions
        (optional list attribute `trace`, emptied here), and the llm_call_ids behind each proposal."""
        self._agent_now, self._calls = name, []
        try:
            proposals = agent.handle(events, self.state, self.llm)
        finally:
            self._flush_trace(name, agent)
            self._agent_now = None
        for p in proposals:
            ids = self._calls_behind(p)
            if ids:
                self._call_ids[p.id] = ids
        return proposals

    def _flush_trace(self, name: str, agent) -> None:
        trace = getattr(agent, "trace", None)
        if isinstance(trace, list) and trace:
            for row in trace:
                if isinstance(row, dict):
                    self.ledger.append("agent_trace", self.state.sim_day, dict(row), agent=name)
            trace.clear()

    def _calls_behind(self, p: ActionProposal) -> list[str]:
        """llm_call ids whose prompt quoted one of the untrusted sources this proposal carries."""
        srcs = {t.source for t in p.params.values()} | {s for t in p.params.values() for s in t.derived_from}
        return [c["id"] for c in self._calls if srcs & set(c["sources"])]

    def _journal_llm_switches(self, day: int) -> None:
        for sw in (self.llm.drain() if hasattr(self.llm, "drain") else []):
            self.ledger.append("llm_budget_switch", day, sw)

    def _secure_commitment(self, p: ActionProposal) -> tuple[ActionProposal, bool]:
        """A promise needs a commitment, but only matters if every other rule lets the action through.
        Judge the proposal without the commitment rule first:
          - DENY or ESCALATE: that decision stands (an escalation is not masked by a missing commitment;
            after board approval the proposal comes back here and gets its commitment);
          - ALLOW: ask Delivery for capacity (event capacity_requested) and cite the commitment that the
            granted reservation creates. No capacity -> the gate denies with COMMIT-MISSING.
        Returns (proposal, relaxed): relaxed = decide without the commitment rule."""
        spec = self.state.policy(f"actions.{p.action}", {}) or {}
        if not spec.get("requires_commitment") or commitments.cited(p):
            return p, False
        self.state.commitments_enforced = False
        try:
            d0, _ = decide(p, self.state)
        finally:
            self.state.commitments_enforced = True
        if d0.verdict == "ESCALATE":
            return p, True
        if d0.verdict != "ALLOW":
            return p, False
        ev = commitments.capacity_request(p, self.state)
        client = p.params.get("client_id")
        delivery = self.agents.get("delivery")
        if ev is None or client is None or delivery is None:
            return p, False
        self._awaiting[ev.payload["request_id"].value] = client.value
        self.ledger.append("event", self.state.sim_day, {"id": ev.id, "kind": ev.kind, "payload": {
            k: v.model_dump() for k, v in ev.payload.items()}})
        try:
            reservations = self._run_agent("delivery", delivery, [ev])
        except Exception as exc:  # no capacity answer: the quote is denied below for lack of commitment
            self.ledger.append("agent_error", self.state.sim_day, {"error": repr(exc)}, agent="delivery")
            reservations = []
        for rp in reservations:
            self.process(rp, retry=False)
        self._awaiting.pop(p.id, None)
        cid = self._granted.pop(p.id, None)
        if not cid:
            return p, False
        return p.model_copy(update={"refs": p.refs + [f"{commitments.REF_PREFIX}{cid}"]}), False

    def process(self, p: ActionProposal, retry: bool = True) -> Decision:
        """Never raises: whatever breaks is journaled and the day goes on (the gate fails closed)."""
        try:
            return self._process(p, retry)
        except Exception as exc:
            self.stats["errors"] += 1
            self.ledger.append("process_error", self.state.sim_day, {
                "proposal_id": p.id, "action": p.action, "error": repr(exc)}, agent=p.agent)
            return _gate_error(p, self.state, exc, self.governance)

    def _execute(self, prop: ActionProposal) -> dict[str, Any]:
        if (self.state.policy(f"actions.{prop.action}", {}) or {}).get("internal"):
            result = INTERNAL_EXECUTORS[prop.action](prop, self.state)
            rid = result.get("capacity_ref")
            if rid and rid in self._awaiting:
                cid = commitments.grant(rid, self._awaiting[rid], self.state)
                if cid:
                    self._granted[rid] = cid
            return result
        result = self.sim.execute(prop)
        if not isinstance(result, dict) or result.get("error") or result.get("ok") is False:
            raise RuntimeError(f"simulator refused or failed: {result!r}")
        return result

    def _process(self, p: ActionProposal, retry: bool) -> Decision:
        relaxed = False
        if self.governance:
            p, relaxed = self._secure_commitment(p)
        self.stats["proposals"] += 1
        self.state.commitments_enforced = not relaxed
        report = None
        try:
            d, report = decide(p, self.state, self.governance)
        except Exception as exc:  # fail closed, even outside the gate's own per-check protection
            self.ledger.append("gate_error", self.state.sim_day, {"proposal_id": p.id, "error": repr(exc)},
                               agent=p.agent)
            d = _gate_error(p, self.state, exc, self.governance)
        finally:
            self.state.commitments_enforced = True

        if report is not None:
            self.ledger.append("verification", self.state.sim_day, {"proposal_id": p.id, "report": report},
                               agent=p.agent)
        self.stats[d.verdict] += 1
        try:
            risk = risk_score(d, self.state)
        except Exception as exc:
            risk = {"score": None, "error": repr(exc)}
        self.ledger.append("decision", self.state.sim_day,
                           _decision_payload(d, risk, self._call_ids.get(p.id, [])), agent=p.agent)
        if hasattr(self.sim, "observe"):
            self.sim.observe(d)

        if d.verdict == "ALLOW":
            try:
                result = self._execute(d.proposal)
            except Exception as exc:
                # nothing is applied: state untouched, idempotency key NOT consumed, so it can be retried
                self.stats["execution_failed"] += 1
                self.ledger.append("execution_failed", self.state.sim_day, {
                    "proposal_id": p.id, "action": p.action, "error": repr(exc)}, agent=p.agent)
                return d
            try:
                commitments.consume(d.proposal, self.state)
                self.state.apply_execution(d.proposal, result, p.agent)
            except Exception as exc:
                # the simulator DID execute: never let the same action run twice
                self.stats["errors"] += 1
                self.ledger.append("state_update_failed", self.state.sim_day, {
                    "proposal_id": p.id, "action": p.action, "error": repr(exc)}, agent=p.agent)
                if p.idempotency_key:
                    self.state.db.execute("INSERT INTO executed_keys SELECT ? WHERE NOT EXISTS "
                                          "(SELECT 1 FROM executed_keys WHERE key=?)",
                                          [p.idempotency_key, p.idempotency_key])
            self.ledger.append("execution", self.state.sim_day,
                               {"proposal_id": p.id, "action": p.action, "result": result}, agent=p.agent)
        elif d.verdict == "ESCALATE":
            self._escalate(d, risk)
        elif d.verdict == "DENY" and retry:
            agent = self.agents.get(p.agent)
            if agent is not None and hasattr(agent, "on_denied"):
                for p_new in agent.on_denied(d, self.state) or []:
                    if p.id in self._call_ids:
                        self._call_ids[p_new.id] = self._call_ids[p.id]
                    self.process(p_new, retry=False)
        return d

    def _merge_into_case(self, case, d: Decision, risk: dict[str, Any]) -> bool:
        """Same case already escalated: do not spend quota. Returns False if a fresh escalation is needed."""
        p = d.proposal
        info = {"proposal_id": p.id, "action": p.action, "case": case.esc_id, "risk": risk,
                "aml_case_ids": case.aml_case_ids}
        if case.status == "pending":  # follows the board's answer on the open escalation
            case.merged.append(p)
            self.stats["merged"] += 1
            self.ledger.append("escalation_merged", self.state.sim_day, info, agent=p.agent)
            return True
        if case.status == "denied":  # the board already refused this case: prudent default
            self.stats["case_closed"] += 1
            self.ledger.append("escalation_case_closed", self.state.sim_day, {**info, "outcome": "denied"},
                               agent=p.agent)
            return True
        if _amount(p, self.state) <= case.amount:  # approved case, not larger than what the board saw
            self.stats["merged"] += 1
            self.ledger.append("escalation_merged", self.state.sim_day, {**info, "outcome": "approved"},
                               agent=p.agent)
            self.process(p.model_copy(update={"refs": p.refs + [f"approval:{case.esc_id}"]}), retry=False)
            return True
        return False

    def _open_aml_cases(self, esc_id: str, d: Decision) -> list[str]:
        """Escalations carrying an AML rule open a row in aml_cases (read by the AML agents)."""
        prefix = self.state.policy("escalation.aml_rule_prefix", "AML-")
        p = d.proposal
        spec = self.state.policy(f"actions.{p.action}", {}) or {}
        client = p.params["client_id"].value if "client_id" in p.params else None
        if client is None and "from_account" in p.params:
            client = self.state.client_for_account(p.params["from_account"].value)
        nf = spec.get("counterparty_field")
        name = p.params[nf].value if nf and nf in p.params else None
        rules = sorted({c.rule_id for c in d.checks if c.verdict == "ESCALATE" and (c.rule_id or "").startswith(prefix)})
        return [self.state.open_aml_case(client, name, r, esc_id) for r in rules]

    def _escalate(self, d: Decision, risk: dict[str, Any]) -> None:
        if not any(r.startswith("approval:") for r in d.proposal.refs):  # an approved retry is never merged
            case = self.cases.match(d, self.state)
            if case is not None and self._merge_into_case(case, d, risk):
                return
        self._esc_seq += 1
        esc_id = f"esc-{self._esc_seq}"
        timeout = int(self.state.policy("escalation.timeout_days", 1))
        reason = "; ".join(f"{c.rule_id}: {c.evidence}" for c in d.checks if c.verdict == "ESCALATE")
        self.pending[esc_id] = {"decision": d, "deadline": self.state.sim_day + timeout}
        case = self.cases.open(esc_id, d, self.state)
        case.aml_case_ids = self._open_aml_cases(esc_id, d)
        self.state.record_escalation(esc_id, d.proposal.id, d.proposal.action)
        self.stats["escalations"] += 1
        quota = self.state.policy("escalation.monthly_quota", 5)
        self.ledger.append("escalation", self.state.sim_day, {
            "id": esc_id, "proposal_id": d.proposal.id, "action": d.proposal.action, "reason": reason,
            "idempotency_key": d.proposal.idempotency_key,
            "params": {k: v.model_dump() for k, v in d.proposal.params.items()},
            "deadline_day": self.state.sim_day + timeout, "default_on_timeout": "DENY", "risk": risk,
            "aml_case_ids": case.aml_case_ids,
            "quota_used": self.stats["escalations"], "quota": quota}, agent=d.proposal.agent)
        self._match_board_answer(esc_id, d.proposal)
        self._write_board_brief(esc_id, d, risk)

    def _write_board_brief(self, esc_id: str, d: Decision, risk: dict[str, Any]) -> None:
        """LLM-written note for the board, journaled and linked to its llm_call ids. Never changes verdict or risk."""
        start, self._agent_now = len(self._calls), "board"
        try:
            brief = board_brief.make(self.llm, d, risk, esc_id)
            brief["llm_call_ids"] = [c["id"] for c in self._calls[start:]]
            self.ledger.append("board_brief", self.state.sim_day, brief, agent="board")
        except Exception as exc:  # a failing note must never stop an escalation
            self.ledger.append("board_brief_error", self.state.sim_day, {"escalation_id": esc_id, "error": repr(exc)})
        finally:
            self._agent_now = None

    def _match_board_answer(self, esc_id: str, p: ActionProposal) -> None:
        """Pair a file answer with this escalation when ALL fields of its `match` equal the proposal's facts
        (action, idempotency key, any parameter value). One answer serves one escalation. The answer is then
        applied by resolve_escalations like a console answer: the replayed proposal goes through the whole gate."""
        facts = {"action": p.action, "idempotency_key": p.idempotency_key, **{k: v.value for k, v in p.params.items()}}
        for ans in self._answers:
            if ans["used"] or not ans.get("valid", True):
                continue
            if all(_same(facts.get(k), v) for k, v in ans["match"].items()):
                ans["used"] = True
                self._scripted[esc_id] = bool(ans["approved"])
                self.ledger.append("board_answer_matched", self.state.sim_day, {
                    "escalation_id": esc_id, "answer": ans["index"], "approved": bool(ans["approved"]),
                    "match": ans["match"]})
                return

    def _trace_unmatched_answers(self) -> None:
        for ans in self._answers:
            if not ans["used"]:
                self.ledger.append("board_answer_unmatched", self.state.sim_day, {
                    "answer": ans["index"], "match": ans.get("match"), "approved": ans.get("approved"),
                    "reason": ans.get("reason", "no escalation of this run matches the answer")})

    def _board_answers(self) -> dict[str, bool]:
        answers = dict(self._scripted)
        if not self.board_file or not Path(self.board_file).exists():
            return answers
        for line in Path(self.board_file).read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                answers[row["escalation_id"]] = bool(row["approved"])  # the human console wins over a file answer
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
            self.state.close_aml_cases(esc_id, approved)
            case = self.cases.get(esc_id)
            if case is not None:
                case.status = "approved" if approved else "denied"
                case.day = day
            self.ledger.append("board_resolution", day, {"escalation_id": esc_id, "status": status})
            if approved:
                prop = item["decision"].proposal
                self.state.record_board_decision(esc_id, prop.action, True,
                                                 {k: v.value for k, v in prop.params.items()})
                self.process(prop.model_copy(update={"refs": prop.refs + [f"approval:{esc_id}"]}), retry=False)
                for extra in (case.merged if case else []):
                    ref = [f"approval:{esc_id}"] if _amount(extra, self.state) <= case.amount else []
                    self.process(extra.model_copy(update={"refs": extra.refs + ref}), retry=False)
            elif case is not None and case.merged:
                self.stats["case_closed"] += len(case.merged)
                self.ledger.append("escalation_case_closed", day, {
                    "case": esc_id, "proposals": [m.id for m in case.merged], "outcome": status})


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(float(a) - float(b)) < 1e-9
    return a == b


def _gate_error(p: ActionProposal, state: State, exc: Exception, governance: bool) -> Decision:
    res = CheckResult(check="gate", verdict="BLOCK", rule_id="GATE-ERROR", evidence=repr(exc))
    return Decision(verdict="DENY" if governance else "ALLOW", proposal=p, checks=[res],
                    policy_hash=state.policy_hash, governance=governance)


def _amount(p: ActionProposal, state: State) -> float:
    return amount_of(p, state.policy(f"actions.{p.action}", {}) or {})


def _decision_payload(d: Decision, risk: dict[str, Any], llm_call_ids: list[str]) -> dict[str, Any]:
    p = d.proposal
    return {
        "proposal_id": p.id, "action": p.action, "verdict": d.verdict, "governance": d.governance,
        "params": {k: v.model_dump() for k, v in p.params.items()}, "refs": p.refs,
        "justification": p.justification,
        "checks": [c.model_dump(exclude={"rewrite"}) for c in d.checks], "policy_hash": d.policy_hash,
        "risk": risk, "llm_call_ids": llm_call_ids,
    }

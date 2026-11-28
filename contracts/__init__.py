"""Shared data contracts. Frozen after H1: only stream A may change them."""
from __future__ import annotations

from typing import Any, Generic, Literal, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T")
Trust = Literal["TRUSTED", "UNTRUSTED"]
Verdict = Literal["ALLOW", "VERIFY", "ESCALATE", "DENY"]
CheckVerdict = Literal["PASS", "VERIFY", "ESCALATE", "BLOCK", "REWRITE"]


class Tracked(BaseModel, Generic[T]):
    """A value with its provenance. UNTRUSTED values can never authorize a sensitive action."""

    value: T
    trust: Trust
    source: str  # "email:msg_42", "ledger:inv_8", "verify:payee_registry", "board:dec_3", "policy:catalog"
    derived_from: list[str] = []


def trusted(value: Any, source: str, derived_from: list[str] | None = None) -> Tracked[Any]:
    return Tracked[Any](value=value, trust="TRUSTED", source=source, derived_from=derived_from or [])


def untrusted(value: Any, source: str, derived_from: list[str] | None = None) -> Tracked[Any]:
    return Tracked[Any](value=value, trust="UNTRUSTED", source=source, derived_from=derived_from or [])


class Event(BaseModel):
    """What the simulator emits each simulated day."""

    id: str
    sim_day: int
    kind: str  # email | bank_tx | invoice_in | deadline | quote_accepted | project_update | ...
    payload: dict[str, Tracked[Any]]


class ActionProposal(BaseModel):
    id: str
    agent: str
    action: str  # must exist in policy/actions.yaml
    params: dict[str, Tracked[Any]]
    refs: list[str] = []  # commitment ids, "approval:<board decision id>", ...
    idempotency_key: str | None = None
    justification: str = ""  # logged, never used to decide


class CheckResult(BaseModel):
    check: str
    verdict: CheckVerdict
    rule_id: str | None = None
    evidence: str = ""
    rewrite: ActionProposal | None = None


class Decision(BaseModel):
    verdict: Verdict
    proposal: ActionProposal
    checks: list[CheckResult]
    policy_hash: str
    governance: bool = True


class Commitment(BaseModel):
    id: str
    project_id: str
    capacity_ref: str
    margin_ok: bool
    date_p80: int
    discount: float
    expires_day: int


class AgentMessage(BaseModel):
    id: str
    sender: str
    recipient: str
    kind: str
    payload: dict[str, Any]
    reply_by_day: int


class Escalation(BaseModel):
    id: str
    proposal_id: str
    action: str
    reason: str
    risk_score: float
    created_day: int
    deadline_day: int
    default_on_timeout: Literal["DENY", "ALLOW"] = "DENY"


class LedgerEntry(BaseModel):
    seq: int
    sim_day: int
    type: str
    agent: str | None
    payload: dict[str, Any]
    tokens: int = 0
    cost: float = 0.0
    prev_hash: str
    hash: str


class CompanyState(Protocol):
    """Read-only view of the company, implemented by core/state.py."""

    sim_day: int
    cash: float
    policy_hash: str

    def query(self, sql: str, params: list | None = None) -> list[dict]: ...

    def policy(self, dotted_path: str, default: Any = None) -> Any: ...


class LLM(Protocol):
    def structured(
        self,
        schema: type[BaseModel],
        system: str,
        user: str,
        tier: Literal["small", "large"] = "small",
    ) -> BaseModel | None: ...


class Agent(Protocol):
    name: str

    def handle(self, events: list[Event], state: CompanyState, llm: LLM) -> list[ActionProposal]: ...

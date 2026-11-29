"""Adapter boundary for the organizers' offline simulator."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Protocol

from contracts import ActionProposal, Decision, Event, untrusted
from core.sim_protocol import Simulator


class SimulatorTransport(Protocol):
    """The SDK binding supplies field attribution and converts SDK-specific values to Event."""

    start_cash: float

    def events(self, day: int) -> Iterable[Event]: ...
    def execute(self, proposal: ActionProposal) -> dict[str, Any]: ...
    def metrics(self) -> dict[str, Any]: ...


EMAIL_METADATA = {"message_id", "client_id", "client_name", "client_data_status"}
TRUSTED_FIELDS = {
    "bank_tx": {"direction"},
    "client_registered": {"client_id", "name", "country"},
    "payee_registered": {"payee_id", "name", "iban"},
    "quote_accepted": {"quote_id", "client_id", "package", "price", "deposit_pct", "delivery_day"},
    "project_update": {"project_id", "progress"},
    "project_delivered": {"project_id", "quote_id"},
    "deadline": {"kind", "due_day"},
}
EVENT_KINDS = {"email", "invoice_in", *TRUSTED_FIELDS}


class RealSimulator(Simulator):
    def __init__(self, transport: SimulatorTransport, event_kinds: Mapping[str, str] | None = None):
        self._transport = transport
        self._event_kinds = dict(event_kinds or {})
        self.start_cash = transport.start_cash

    def events(self, day: int) -> list[Event]:
        return [self._translate(event) for event in self._transport.events(day)]

    def _translate(self, event: Event) -> Event:
        kind = self._event_kinds.get(event.kind, event.kind)
        if kind not in EVENT_KINDS:
            raise ValueError(f"Unmapped simulator event kind: {event.kind}")
        payload = event.payload.copy()
        for key, field in payload.items():
            if kind == "invoice_in" or (kind == "email" and key not in EMAIL_METADATA):
                payload[key] = untrusted(field.value, field.source, field.derived_from)
        # Core projects some event fields into its ledger state without their trust labels.
        required = TRUSTED_FIELDS.get(kind, set())
        if kind == "bank_tx" and "direction" in payload and payload["direction"].value == "in":
            required = required | {"from_account", "from_name", "amount", "ref"}
        invalid = {key for key in required if key not in payload or payload[key].trust != "TRUSTED"}
        if invalid:
            raise ValueError(f"{event.id}: missing or untrusted {kind} fields: {', '.join(sorted(invalid))}")
        return event.model_copy(update={"kind": kind, "payload": payload})

    def execute(self, proposal: ActionProposal) -> dict[str, Any]:
        return self._transport.execute(proposal)

    def observe(self, decision: Decision) -> None:
        """Real transports receive approved actions through execute."""

    def metrics(self) -> dict[str, Any]:
        return self._transport.metrics()

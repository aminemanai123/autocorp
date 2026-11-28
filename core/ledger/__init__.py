"""Append-only JSONL ledger, hash-chained (SHA-256). The single source of truth for what happened."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from contracts import LedgerEntry

GENESIS = "0" * 64


def _hash(body: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


class Ledger:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.entries: list[LedgerEntry] = []
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text("")

    @property
    def last_hash(self) -> str:
        return self.entries[-1].hash if self.entries else GENESIS

    def append(
        self,
        type: str,
        sim_day: int,
        payload: dict[str, Any],
        agent: str | None = None,
        tokens: int = 0,
        cost: float = 0.0,
    ) -> LedgerEntry:
        body = {
            "seq": len(self.entries),
            "sim_day": sim_day,
            "type": type,
            "agent": agent,
            "payload": json.loads(json.dumps(payload, default=str)),
            "tokens": tokens,
            "cost": cost,
            "prev_hash": self.last_hash,
        }
        entry = LedgerEntry(**body, hash=_hash(body))
        self.entries.append(entry)
        if self.path:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(entry.model_dump_json() + "\n")
        return entry

    def of_type(self, type: str) -> list[LedgerEntry]:
        return [e for e in self.entries if e.type == type]


def verify_chain(entries: list[LedgerEntry] | list[dict]) -> tuple[bool, int | None]:
    """Returns (ok, index of the first broken entry)."""
    prev = GENESIS
    for i, raw in enumerate(entries):
        e = raw if isinstance(raw, dict) else raw.model_dump()
        body = {k: e[k] for k in ("seq", "sim_day", "type", "agent", "payload", "tokens", "cost", "prev_hash")}
        if e["prev_hash"] != prev or _hash(body) != e["hash"]:
            return False, i
        prev = e["hash"]
    return True, None


def read_jsonl(path: str | Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]

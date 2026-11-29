"""Check that agent traces and llm_call entries of a ledger agree.

uv run python scripts/verify_demo_traces.py docs/demo/ledger.jsonl

For every agent_trace that cites an llm_call_id: the call exists, was made by the same agent, and its input hash
equals the hash recomputed from the email of that trace (same source, same text). A call is cited at most once; every
llm_call_ids of a decision must exist. Exit code 1 on any discrepancy.
"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # run from anywhere, no PYTHONPATH needed
from agents.business.common import current_email_text  # noqa: E402
from agents.business.growth import SYSTEM  # noqa: E402
from core.ledger import read_jsonl  # noqa: E402
from core.llm import wrap_untrusted  # noqa: E402


def main(path: str) -> int:
    entries = read_jsonl(path)
    events = {e["payload"]["id"]: e["payload"] for e in entries if e["type"] == "event"}
    calls = {e["payload"]["id"]: e for e in entries if e["type"] == "llm_call"}
    traces = [e for e in entries if e["type"] == "agent_trace"]
    cited = [t for t in traces if t["payload"].get("llm_call_id")]
    problems = []
    for t in cited:
        call, ev = calls.get(t["payload"]["llm_call_id"]), events.get(t["payload"]["event_id"])
        if call is None or ev is None:
            problems.append(f"#{t['seq']}: unknown call or event")
            continue
        body, subject = ev["payload"]["body"], ev["payload"]["subject"]["value"]
        text = current_email_text(body["value"] if isinstance(body["value"], str) else "",
                                  subject if isinstance(subject, str) else "")
        digest = hashlib.sha256(f"{SYSTEM}\x00{wrap_untrusted(body['source'], text)}".encode()).hexdigest()[:16]
        if digest != call["payload"]["input_hash"] or call["agent"] != t["agent"]:
            problems.append(f"#{t['seq']}: call {call['payload']['id']} is about another input or agent")
    bad_decisions = [e["seq"] for e in entries if e["type"] == "decision"
                     for i in e["payload"].get("llm_call_ids", []) if i not in calls]
    twice = len(cited) - len({t["payload"]["llm_call_id"] for t in cited})
    print(f"{len(cited)} traces cite a call, {len(traces) - len(cited)} do not; {len(calls)} llm_call; "
          f"{len(problems)} mismatches; {twice} call cited twice; {len(bad_decisions)} decisions cite an unknown call")
    for line in problems:
        print(" ", line)
    return 1 if problems or twice or bad_decisions else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "docs/demo/ledger.jsonl"))

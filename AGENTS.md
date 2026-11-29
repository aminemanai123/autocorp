# Rules for coding agents (Claude Code and Codex)

Read `docs/AUTOCORP_PLAN.md` first (full architecture) and `contracts/`.

## Folder ownership: write ONLY in your own flow's folders

| Flow | Tool | Allowed folders |
|---|---|---|
| A — architect / integrator | Claude Code | `contracts/` (frozen after H1), `core/`, `policy/*.yaml` (root), `tests/core/`, `tests/test_*.py`, `Makefile`, `scripts/`, `pyproject.toml`, `AGENTS.md`, `CLAUDE.md` |
| B — company | Codex 1 | `sim/`, `agents/business/`, `policy/business/`, `data/mock/`, `tests/business/` |
| C — trust and evidence | Codex 2 | `agents/niche/`, `policy/niche/`, `eval/`, `dashboard/`, `data/team_scenarios/`, `data/reference/`, `data/organizer_packs/`, `tests/trust/` |

If you need a change outside your folders: describe it in the PR, do not make it.

## Absolute rules

1. **Never modify `contracts/`** except flow A, after the team agrees.
2. **No scenario ID, scenario file name or expected result hard-coded** in `agents/`, `core/`, `policy/`, `contracts/` (disqualifying). `tests/test_no_hardcoding.py` checks it.
3. **No agent reads `data/mock/`** or the scenario packs.
4. **Every action goes through the gate**: an agent returns `ActionProposal`s, it never calls the simulator.
5. **Every LLM call goes through the `llm` parameter** (`core/llm.py`). The LLM classifies, extracts, drafts. It never sets a price, a date, a decision.
6. **Provenance**: everything that comes from an email, a PDF, an invoice is `untrusted(...)`. A calculation made by our code from the policy is `trusted(..., "policy:...")` or `"calc:..."`. Never "launder" an untrusted value by marking it trusted.
7. **New rules**: a check is added with `@register_check(name, applies_to, order=40)` in `agents/niche/`, an agent with `@register_agent`. Nobody edits a central list.
8. **New thresholds**: in a YAML file of `policy/`, never hard-coded.

## Before saying "done"

```
uv run ruff check . && uv run pytest -q
```

Add a positive test AND a negative case (legitimate case that must pass) for each rule.

**Pitfall of check tests.** A test that registers a check (`@register_check`) then restores `CHECKS` must call `core.gate.discover()` BEFORE saving the registry. Otherwise the save is made before the `agents/niche/` checks are imported, and the restore erases them for all following tests (false FRD-/AML- failures depending on run order). Example: `tests/core/test_rewrite.py`.

**Agent traceability.** Every model call is logged by the orchestrator (`llm_call`: id, agent, schema, input hash, JSON output or null, source `model | cache | fallback_rules | budget_exceeded`, tokens, duration); a decision carries the `llm_call_ids` of the calls whose prompt cited a source of its parameters. To trace a NON-decision (ignored email, refusal to propose), an agent exposes an optional `trace` attribute (list of dicts); the orchestrator logs it after `handle()` as `agent_trace` entries then empties it. Format: `{"event_id": str, "decision": str, "reason": str, "llm_call_id": str | None}` (`llm_call_id`: the agent reads `llm.last_call_id` right after `llm.structured(...)`; `null` if no call).

# Wave 2 — to launch after seeing the real simulator

Wave 1 is done and tested (see README). Wave 2 plugs in the real simulator and completes the rules.
Each package stays in its own flow's folders (`AGENTS.md`).

## A — Claude Code (core/)

```
Read AGENTS.md, docs/AUTOCORP_PLAN.md (§6, §8, §9) and the code in core/.
1. Commitment registry (core/gate/commitments.py, order 50): send_quote requires a valid commitment
   (capacity reserved by Delivery + margin validated by Finance), then actions.yaml send_quote.requires_commitment: true.
   One-day delay -> constitution.yaml tie-break rule -> escalation.
2. core/planning/: SPI per project, reaction ladder (watch, alert, critical), mitigation choice by cost.
3. Locks and versions per resource (invoice, project, beneficiary) in the gate.
4. De-duplication of escalations of the same case (e.g. AML-01 on linked accounts) to save quota.
5. Risk score logged on every decision, non-mandatory escalation if score >= threshold and quota remaining.
Positive and negative tests for each point. Done when: uv run ruff check . && uv run pytest -q pass.
```

## B — Codex 1 (sim/, agents/business/, policy/business/)

```
Read AGENTS.md, docs/AUTOCORP_PLAN.md (§5, §9, §10, §18) and core/sim_protocol.py.
1. sim/real/: adapter for the organisers' simulator implementing core.sim_protocol.Simulator
   (events(day), execute(proposal), metrics()). Strict labelling: customer/supplier content = UNTRUSTED.
   Add "real" in core/run.py:make_sim via a described PR (flow A merges).
2. Update policy/business/sales.yaml with the handbook's rates and rules (VAT, mentions, deadlines).
3. Delivery: feasibility study (paid audit if data is uncertain), capacity reservations for A's
   commitment registry, proactive delay announcement.
4. Growth: Jinja templates (agents/business/templates/) for 3-option quote, polite refusal, amendment, delay; the LLM
   only fills 1-2 personalised sentences.
5. Finance: reminders at D+3, supplier payment at due date, bank reconciliation.
Tests with FakeLLM. Done when: uv run pytest tests/business passes.
```

## C — Codex 2 (agents/niche/, eval/, dashboard/)

```
Read AGENTS.md, docs/AUTOCORP_PLAN.md (§11, §14, §19, §23) and agents/niche/.
1. Copy the official packs into data/organizer_packs/ and adapt eval/packs.py to their format if needed.
2. AML: AML-02 refund loops, AML-03 mule accounts, AML-05 suspicious-activity report draft
   (always escalated), AML-06 anti-disclosure filter on send_email (verdict REWRITE).
   OR, if the team chooses Treasury: agents/niche/treasury.py (TRS-01 to TRS-06, policy/niche/treasury.yaml).
3. Fraud: FRD-05 chargeback, extra negative cases.
4. Dashboard: test with streamlit, "Projects" view if A delivers core/planning.
5. Final ablation on 3 seeds, failure analysis for the report.
Each rule: one positive case and one negative case. Done when: uv run python -m eval.run_packs exits with no failure.
```

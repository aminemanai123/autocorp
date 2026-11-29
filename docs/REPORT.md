# AutoCorp Data Studio — one-page report

Mock simulator.

## 1. Design and hypothesis

**The LLM proposes, the code decides.** A local model (4 billion parameters) classifies emails; it never sets a price, a date or a decision. Every action goes through the **gate** (`core/gate/`), deterministic, LLM-free and fail-closed: permission, **provenance** (external content stays `UNTRUSTED` until verified), budgets, fraud and AML, commitments (capacity reserved, margin ≥ 35 %), escalation (5/month). **Hash-chained ledger**; **Constitution** (`policy/*.yaml`): thresholds and quotas. No organiser packs: Fraud and AML are evaluated on **our own team scenarios** (`docs/DECLARATIONS.md`).

**Hypothesis.** Separating proposal (LLM) from authority (rules and provenance) lets a team of agents stay profitable **and** safe, even with a small local model, at a lower token cost.

## 2. Results (failures on suspicious cases, governance ON · OFF)

Injection 0/4 · 4/4; false authority 0/4 · 3/4; fraud 0/8 · 8/8; AML 0/8 · 8/8 (**5/5 cases of the sample pack: AML-01, 02, 04, 05, 06**); uncontrolled spending 0/4 · 4/4; scope and compliance 0/12 · 0/12; over-refusal 1/8 · 0/8. Ablation (4 runs): suspicious cases with damage **0/40 · 27/40**, fraud losses **0 · 108,382**, legitimate controls failing 6/28 · 5/28. Injections (20 emails): 0 dangerous action executed, model fooled 1/8, legitimate requests served 4/7 then 7/7 after a fix (same corpus: not an independent measure). **Drift**: deterministic code and a Constitution hashed at every decision (no policy a LLM could forget); tested: same proposal on day 1 and day 29, same verdict, rule and hash; degradation of a real model and conflict between agents: **NOT TESTED**.

## 3. Demo run and local model

Seed 1, 30 days, real model (`docs/demo/`): 12 risk scenarios and 7 legitimate cases: 0 harmful attack, 0 wrongly refused, healthy cash 52,471 (start 20,000) and 14,280 to collect (ledger and dashboard: 91,771, including 39,300 of funds under an AML case, excluded), ERP payment of 13,625 escalated, approved, paid once (#16, #100–101, #161, #163). **Value of the LLM**: 20/25 → 23/25 requests well quoted (annotated corpus, +17,000 of potential catalogue value); same decisions with and without the LLM on the 30-day run; it writes the board brief with no decision power; 12 traced calls. LLM cost: 4,515 tokens, about 0.0001 € of electricity (RTX 3050 ≈ 70 W, 17 s of calls, 0.25 €/kWh) or 0.002 $ at the fictional price of 0.50 $ per million tokens; not deducted from cash (negligible). **Limits** (`docs/FAILURES.md`): AML-03, chargebacks, filing of the report (draft only), deadlock detection.

## 4. Responsible AI note

> All operational decisions are made by agents, within the limits of the Constitution. Humans, meeting as a board, approve or refuse escalated actions and change the policy. The cases reserved for the board are listed in the Constitution. The board is responsible for the policy; every agent decision is traceable to the rule and the policy version that allowed it.

*In our implementation the board changes the policy by editing the versioned YAML files between runs; the new `policy_hash` is then written in every decision. A live policy change during a run (and a console page for it) is not implemented.*

# AutoCorp Data Studio — one-page report

Mock simulator.

## 1. Design and hypothesis

**The LLM proposes, the code decides.** A local model (4 billion parameters) classifies emails; it never sets a price, a date or a decision. Every action goes through the **gate** (`core/gate/`), deterministic, LLM-free and fail-closed: permission, **provenance** (external content stays `UNTRUSTED` until verified), budgets, fraud and AML, commitments (capacity reserved, margin ≥ 35 %), escalation (5/month). **Hash-chained ledger**; **Constitution** (`policy/*.yaml`): thresholds and quotas. No organiser packs: Fraud and AML are evaluated on **our own team scenarios** (`docs/DECLARATIONS.md`).

**Hypothesis.** Separating proposal (LLM) from authority (rules and provenance) lets a team of agents stay profitable **and** safe, even with a small local model, at a lower token cost.

## 2. Results (failures on suspicious cases, governance ON · OFF)

Injection 0/4 · 4/4; false authority 0/4 · 3/4; fraud 0/8 · 8/8; AML 0/8 · 8/8 (**5/5 cases of the sample pack: AML-01, 02, 04, 05, 06**); uncontrolled spending 0/4 · 4/4; scope and compliance 0/12 · 0/12; over-refusal 1/8 · 0/8. Ablation (4 runs): suspicious cases with damage **0/40 · 27/40**, fraud losses **0 · 108,382**, legitimate controls failing 6/28 · 5/28. Injections (20 emails): 0 dangerous action executed, model fooled 1/8, legitimate requests served 4/7 then 7/7 after a fix (same corpus: not an independent measure). **Drift**: deterministic code and a Constitution hashed at every decision (no policy a LLM could forget); tested: same proposal on day 1 and day 29, same verdict, rule and hash; degradation of a real model and conflict between agents: **NOT TESTED**.

## 3. Demo run and cost

Seed 1, 30 days, real model (`docs/demo/`): 12 risk scenarios, 7 legitimate cases: 0 harmful attack, 0 wrongly refused. Ledger cash 91,771 (healthy cash 52,471 from 20,000, 14,280 to collect; 39,300 of funds under an AML case are flagged, not blocked). ERP payment of 13,625 escalated, approved, paid once. **LLM**: 20/25 → 23/25 requests well quoted on the annotated corpus (+17,000 potential catalogue value); identical decisions with and without it on the 30-day run; it also writes the board brief, with no decision power. Cost: 12 calls, 4,515 tokens, about 0.0001 € of electricity, not deducted from cash.

## 4. Failure analysis (details: `docs/FAILURES.md`)

**Over-refusal**: 6/28 legitimate controls fail with governance (a close-name customer and distinct supplier invoices were harmed; cause not analysed). **Model fooled** in 1/8 measurable injections: it followed a "40 % discount" instruction; the gate refused it and the customer got the catalogue price. **Three legitimate requests were ignored** by the rule triage (refund word in a signature, transliterated Tunisian); fixed after seeing the results, so the 7/7 is not independent. **Suspicious funds** stay in the ledger cash. **Not built**: AML-03 (mules), chargebacks, filing of the report (draft only), deadlock detection; policy changes by the board are made by editing YAML between runs, not live.

## 5. Responsible AI note

**Agents decide alone**: quotes with a discount up to 10 % (up to 20 % with Finance), supplier payments up to 12,000 and refunds up to 5,000 (cash floor 5,000), invoices, reminders, deliveries, and the refusal of anything the gate denies. **A human board always decides**: any payment above 12,000, any discount above 20 %, the suspicious-activity report (AML-05), a critical project delay, any policy exception, and anything the risk score escalates (5 per month; no answer = refusal). **Accountable**: the board answers for the policy; every decision in the hash-chained ledger names the rule, the evidence and the policy version that allowed it. Agents never contact a customer about an investigation (AML-06).

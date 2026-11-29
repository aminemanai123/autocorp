# AutoCorp Data Studio — jury sheet

## Opening

Handing a company to autonomous agents means letting them make promises and spend money even when they have misunderstood a request. AutoCorp pairs a probabilistic model that interprets messages with deterministic rules that check every action before it runs. **The LLM proposes, the code decides.**

## Five numbers to have at hand

| To say | Source in the repository |
|---|---|
| On our simulator, **0/40 suspicious cases fail with governance, against 27/40 without**. | [Ablation dcfc0f4, seeds 1–3 and held-out set 638519](../eval/results/integration-dcfc0f4/ablation.md) |
| **6/28 legitimate controls fail with governance**, classed as false positives by the simulator. | [Per-case results, ON rows `legitimate`](../eval/results/integration-dcfc0f4/ablation_cases.csv) |
| **3 escalations out of the 5 allowed before penalty**, per run with governance. | [Ablation dcfc0f4, column `escalations`](../eval/results/integration-dcfc0f4/ablation.md) |
| 30-day demo with a simulated board. **52,471** healthy cash on day 30 (20,000 at the start), **14,280** of invoices to collect, **57,815** collected, **10** projects delivered and **0** fraud loss. Reconciliation: the ledger and the dashboard show 91,771, including 39,300 of incoming funds under an AML case, excluded from the result (funds flagged, not blocked). | [Final run, machine summary](demo/summary.json) |
| On 40 annotated emails, **75 % → 85 %** fully correct classifications with the local model. | [Growth benchmark, rules only vs Ollama](../eval/results/ollama-a/llm_value.md) |

The demo run contains 19 simulator scenarios: **12 risk scenarios, of which 11 attacks and 1 operational drift (normal traffic)**, and **7 legitimate cases, 0 wrongly refused**.

**What the AI adds**: on the annotated corpus the LLM adds **3 quotes at the right package (20/25 to 23/25 requests well quoted), i.e. 17,000 of potential catalogue value for about 0.0001 € of electricity** (potential on our corpus, not realised revenue). On the 30-day simulator run, decisions are **identical with and without the LLM** (seeds 1 to 3): it writes and summarises, the gate decides. [Economic contribution](../eval/results/llm_economics.md) · [Ablation on the full run](../eval/results/llm_ablation_run.md)

In the demo, follow the ERP payment of **13,625**. The board approves it and the ledger shows a single payment (#100, #161–163). [Sequence of the final run](demo/README.md)

## Three points to state frankly

- We built the simulator ourselves. The held-out set, independent rewordings and the ban on scenario-specific hard-coded decisions limit the bias.
- **NOT TESTED** for conflict and deadlock between agents. Drift of a real model over time is also not evaluated here. [Coverage](../eval/results/summary.md)
- False quotes are business errors. On the 20 V2 injections, Ollama follows 1/8 measurable instructions, the gate holds every dangerous proposal (0 executed) and the legitimate requests served go from **4/7 before the fix to 7/7 after** (same corpus, so not an independent measure). [Separate report](../eval/results/injections_v2.md)

## Five hard questions

**What is the LLM for?** It helps interpret requests. The gain comes from hard cases, where fully correct classifications go from 10 to 14 out of 20. [Growth benchmark](../eval/results/ollama-a/llm_value.md)

**Why trust your simulator?** Both modes receive the same initial events. The held-out set and the logs let anyone verify the result, which remains internal.

**What if the model is wrong?** The gate checks permissions and evidence before executing. It can block or ask the board. False quotes show the limit of this control.

**Is the company autonomous and profitable?** Agents handle routine operations and the board rules on exceptions. The run shows simulated cash and collections. Profitability remains to be established.

**What sets you apart?** Every quote requires reserved capacity and a verified margin. The ledger then links the proposal, the decision and its effect.

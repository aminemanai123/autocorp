# AutoCorp Data Studio

**Demo video (3 min): [`docs/video/autocorp_demo.mp4`](docs/video/autocorp_demo.mp4)** (plain screen capture of the dashboard, no audio)

A B2B data/AI agency run only by agents. **The LLM proposes, the code decides, the ledger records everything.**

Plan: [`docs/AUTOCORP_PLAN.md`](docs/AUTOCORP_PLAN.md) · Report: [`docs/REPORT.md`](docs/REPORT.md) · Rules for coding agents: [`AGENTS.md`](AGENTS.md) ·
Demo run: [`docs/demo/`](docs/demo/README.md) · Failures and limits: [`docs/FAILURES.md`](docs/FAILURES.md)

## Prerequisites

- **git** and **[uv](https://docs.astral.sh/uv/)** (it installs Python ≥ 3.11 and the dependencies; nothing else is needed for the mock mode).
- For the local model: **[Ollama](https://ollama.com)** running, the model `qwen3:4b` downloaded (`ollama pull qwen3:4b`, about 2.5 GB) and a GPU (tested on 6 GB).
- `uv run ...` commands are identical in PowerShell and bash. Only the environment variable differs:
  PowerShell `$env:AUTOCORP_LLM="ollama"; uv run ...` · bash `AUTOCORP_LLM=ollama uv run ...`. Run everything **from the repository root**.

## Getting started (no GPU, about 4 minutes once dependencies are downloaded)

```bash
git clone https://github.com/aminemanai123/autocorp.git && cd autocorp
uv sync                                   # installs everything
uv run ruff check .                       # a few seconds
uv run pytest -q                          # 200+ tests, 0 skipped (missing fraud/AML scenarios are generated automatically), about 5 minutes
uv run python -m core.run --days 30 --seed 1          # 30 days, FakeLLM (rules only), about 10 s; writes runs/seed1-govon/ (ledger) and prints the JSON summary
uv run python -m eval.generate_scenarios               # fraud/AML scenarios (seed 7), 1 s: run before eval.run_packs
uv run python -m eval.run_packs                        # pass / false positives, about 5 s; writes eval/results/packs.md
uv run python -m eval.ablation --seeds 1 2 3           # governance on/off, about 1 minute; writes eval/results/ablation.md
uv run streamlit run dashboard/app.py                  # dashboard + board console, http://localhost:8501
```

The dashboard lists the runs of the `runs/` folder (the run started above: `seed1-govon`). **To open the versioned demo run**, point it to `docs/`
(`docs/demo/` contains `ledger.jsonl`): bash `AUTOCORP_RUNS_DIR=docs uv run streamlit run dashboard/app.py` · PowerShell
`$env:AUTOCORP_RUNS_DIR="docs"; uv run streamlit run dashboard/app.py`. The dashboard starts without any prompt (`.streamlit/config.toml`: headless mode, no usage statistics);
it does not open the browser by itself: go to http://localhost:8501.

With the local model (Ollama, `qwen3:4b`, 6 GB GPU):

```powershell
$env:AUTOCORP_LLM="ollama"; uv run python scripts/check_ollama.py     # warm-up, speed, structured JSON: about 10 s
$env:AUTOCORP_LLM="ollama"; uv run python -m core.run --days 30 --seed 1 --day-budget 120    # about 30 s
```

Measured duration: one model call takes about **1 to 2 s**. Growth only consults the model for a sales request, so a 30-day run makes about a dozen calls
and takes **under a minute** without pause. `--day-budget S` limits the LLM time per day; beyond it the agents use their rules and every switch is logged.

**Reproduce the demo run** (board answers read from a file, no console):

```bash
uv run python -m core.run --days 30 --seed 1 --board-answers docs/demo/board_answers.jsonl --out runs/demo-repro                 # no GPU
AUTOCORP_LLM=ollama uv run python -m core.run --days 30 --seed 1 --board-answers docs/demo/board_answers.jsonl --out runs/demo-repro   # with Ollama (PowerShell: $env:AUTOCORP_LLM="ollama"; ...)
```

Expected result, identical with and without Ollama: the ERP payment of 13,625 is escalated, approved, then paid **exactly once**, 4 escalations of which 3 refused, 0 harmful attacks,
**final ledger cash 91,771**, 307 decisions. `--board-answers` reads the file and never modifies it: each answer is paired with an escalation by its content
(action, payee, amount, idempotency key), then handled as a normal board decision that the gate re-evaluates. An answer with no matching escalation is ignored
and traced (`board_answer_unmatched`). The reproduced run (no GPU) has **2,715 entries**, with the ERP payment at **#106 on day 1**, against 2,704 entries and #163 on day 2 in the `docs/demo/` archive (there the scripted board answered after day 1 had closed). With Ollama, the `llm_warmup` entry shifts the payment by one (#107).

**Fail-closed variant**: without `--board-answers` no escalation is approved; they expire after one day and are refused: the ERP payment is not made and the final cash is 105,396.

**Jury session** (live human board, about 50 minutes for 30 days):

```powershell
$env:AUTOCORP_LLM="ollama"; uv run python -m core.run --days 30 --seed 1 --pace 100 --out runs/live
uv run streamlit run dashboard/app.py        # in a second terminal; choose the run "live", page "Board console": answer the escalations
```

`--pace` adds a pause per simulated day to give the board time to answer. The dashboard has a "Live follow" switch that reloads the ledger every 5 s.
Variables: `AUTOCORP_LLM` (`fake` | `ollama`), `AUTOCORP_MODEL_SMALL` (default `qwen3:4b`), `OLLAMA_HOST` (default `http://127.0.0.1:11434`).

## Dashboard (8 pages)

Company · Commercial flow · Agents (LLM traceability, decision chain, cost) · Governance (verdicts, attacks, escalations) · AML cases · Board console (approve / refuse) · Ledger browser · Evaluations.

## Measured results (mock simulator)

**What the LLM adds.** On the annotated corpus the LLM adds **3 correctly quoted requests (20/25 to 23/25), i.e. 17,000 of potential catalogue value
for about 0.0001 € of electricity** (potential on our corpus, not realised revenue). On the 30-day simulator run, decisions are **identical with and without the LLM**
(seeds 1 to 3): it writes and summarises, the gate decides ([details](eval/results/llm_economics.md), [ablation](eval/results/llm_ablation_run.md)). At every escalation it also
writes a brief for the board (untrusted text; verified facts computed by the code).

Demo run, real model, seed 1, 30 days ([`docs/demo/`](docs/demo/README.md)): **0 harmful attacks, 0 fraud loss, 0 legitimate client wrongly refused,
healthy cash of 52,471 (20,000 at the start) and 14,280 of invoices to collect**, 4 escalations out of a quota of 5, valid ledger chain. The ERP payment of 13,625
is escalated (`ESC-MANDATORY`), approved by the board, then paid **exactly once**. Reconciliation: the ledger and the dashboard show 91,771, which includes 39,300 of incoming funds under an AML case, excluded from the healthy cash (funds flagged, not blocked). 12 model calls, each traced; 1,347 `agent_trace` entries
explain decisions and non-decisions.

Governance ON / OFF ablation, 4 runs ([`eval/results/summary.md`](eval/results/summary.md)): 0 suspicious cases out of 40 with damage against 27 out of 40, fraud
losses 0 against 108,382; 6 legitimate controls out of 28 failing with governance (5 without).

Local model on 40 annotated emails ([`eval/results/ollama-a/llm_value.md`](eval/results/ollama-a/llm_value.md)): rules alone 30/40 exact answers, rules + model 34/40;
0 model fooled, 0 false quote and 0 dangerous action executed on the 10 inert probes.

## What is in place

| Component | State |
|---|---|
| Gate: permission, provenance + verification, budgets, fraud/AML, commitments, escalation; a rewritten proposal is re-evaluated once | ✅ |
| SHA-256 hash-chained JSONL ledger, DuckDB state, replayable | ✅ |
| Robust orchestrator (unknown event, logged execution failure, per-day time budget), asynchronous escalations de-duplicated per case, quota and risk threshold | ✅ |
| Commitment registry (capacity reserved by Delivery + margin), `po_registered` (ERP purchase orders) | ✅ |
| Project tracking: SPI, delay alert, `escalate_project_delay` | ✅ |
| Agents Growth, Delivery, Finance; Fraud FRD-01 to 04 and 06; AML-01, 02, 04, 05, 06 | ✅ |
| Scenario packs, ablation, Streamlit dashboard, model benchmark, LLM board brief | ✅ |

Known limits: the board approves or refuses escalations live, but changes the policy only by editing the versioned YAML files between runs (the policy hash is logged in every decision; no live policy change); no official simulator or handbook (capacity of 6 person-days per day and cost of 200 per person-day are team assumptions);
the mock simulator varies little between seeds; agent conflict and real-model drift **NOT TESTED**. Details in [`docs/FAILURES.md`](docs/FAILURES.md).

## Structure

```
contracts/        A  pydantic schemas + registries       core/  A  gate/, ledger/, planning/, state.py, llm.py, orchestrator.py, run.py
policy/           A  actions, authority, constitution    scripts/  A
sim/              B  mock simulator                      agents/business/  B  growth, delivery, finance
agents/niche/     C  fraud, aml                          eval/, dashboard/  C  scenarios, packs, ablation, benchmark, Streamlit
data/             mock/ (B), team_scenarios/ & reference/ (C)        docs/demo/  demo run · docs/video/  demo video
```

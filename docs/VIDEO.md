# Demo video · 3 minutes maximum

> The submitted video is [`docs/video/autocorp_demo.mp4`](video/autocorp_demo.mp4): a plain screen capture of the English dashboard, no voice, captions or music. The storyboard below is the earlier narrated plan on the archived demo run.

## Source and shooting

A single run for the dashboard, the ledger extracts and the results on screen. The [final Ollama archive](demo/README.md), published in
`8b65de0`, contains 30 simulated days with `qwen3:4b`. The edit shows a replay of synthetic data. The board of the archived run was played by
a script. Show these two facts from the first shot.

From the repository root, verify the ledger and open the dashboard.

```powershell
uv run --locked python -c "from core.ledger import read_jsonl,verify_chain; assert verify_chain(read_jsonl('docs/demo/ledger.jsonl')) == (True, None)"
uv run --locked python scripts/verify_demo_traces.py docs/demo/ledger.jsonl
$env:AUTOCORP_RUNS_DIR = 'docs'
uv run --locked streamlit run dashboard/app.py
```

Select the `demo` run. In the captions below, `#N` is the
`seq` value of [ledger.jsonl](demo/ledger.jsonl). Show the traces and
executions in the ledger, the verdicts in the **Governance** page, and
the archived statuses in **AML cases** and **Board console**. Past answers are visible in the
ledger. During the shoot, use these archived answers.

| Time | Day and landmarks | Image and narration |
| --- | --- | --- |
| 0:00–0:20 | `demo` archive | **Company**, with the intact ledger chain. Growth proposes, Delivery commits its capacity, Finance invoices and reconciles. Fraud and AML check. The code applies the Constitution. The simulated board answers escalations. |
| 0:20–0:37 | Day 0 **#25**, **#26** · Day 1 **#61 → #62 → #76** | On day 0, an ignored email leaves the reason and `llm_call_id: null`. On day 1, the local model handles a quote request. Overlay `llm-1` on the call, the Growth trace and `llm_call_ids: ["llm-1"]` on the decision. The call uses 372 tokens. |
| 0:37–1:15 | Day 1 **#76** · days 2, 4, 14, 16 | Follow **Medina Retail** by identifiers. Dashboard sold for 7,500 excl. VAT (`Q-671`). Deposit `INV-691` invoiced day 2 and collected day 4 (2,677.50 incl. VAT). Delivery delivers `P-675` day 14. Balance `INV-895` invoiced day 14 and collected day 16 (6,247.50 incl. VAT). Both invoices carry the same quote. |
| 1:15–2:08 | Day 10 · invoice `INV-S1-910` | Make the invoice appear when it arrives in the replay. Enlarge the `invoice:pdf` provenance, the gap with the registry and the `FRD-02 · DENY` verdict in **Governance**. Show that `finance-d10-47` counts zero executions. The risk is the transfer to a forged IBAN. |
| 2:08–2:32 | Day 5 **#383 → #402** · day 10 **#820 → #905** · day 19 **#1836 → #1863** | **Governance**, then **Board console** and **AML cases**. Show the three recorded refusals: critical delay, name match `Volkov Industriall Grup` (AML-04) and structured transfers (AML-01). The budget used is 4 out of 5. |
| 2:32–2:45 | End of the simulated month | **Company**. Cash 91,771, 10 projects delivered, no fraud loss. The ledger records 4,515 tokens for a simulated cost of 0.00903. On screen, flag a documented limit: inter-agent conflict and drift of a real model were not tested. |
| 2:45–3:00 | Day 0 **#16** → day 1 **#100** → day 2 **#161 → #163** | Four short shots. Purchase order `PO-ERP-47` from the ERP. Mandatory escalation `ESC-MANDATORY` of the 13,625 payment, case `esc-1` (**#101**). Approval recorded. After the `ALLOW` replay (**#162**), a single payment of 13,625. End on the execution. |

To film the evidence outside the decisions grid, load the archive
read-only. The identifier filters make it possible to follow the quote
and the synthetic invoice without searching by position in the file.

```powershell
$entries = Get-Content -Encoding utf8 'docs/demo/ledger.jsonl' |
  ForEach-Object { $_ | ConvertFrom-Json }
$entries | Where-Object seq -in 25,61,62,76 | ConvertTo-Json -Depth 20
$entries | Where-Object { $_.type -eq 'decision' -and
  $_.payload.proposal_id -eq 'finance-d10-47' } | ConvertTo-Json -Depth 20
$entries | Where-Object seq -in 16,100,101,161,162,163 | ConvertTo-Json -Depth 20
```

# AutoCorp Data Studio · Jury demo

**4 min 20 spoken.** One person speaks, another drives the screens. The jury can approve or refuse a supplier payment of 13,625 in the simulator. The full month is presented from the [archived final run](demo/README.md).

> Note: page names refer to the English dashboard: Company, Commercial flow, Agents, Governance, AML cases, Board console, Ledger, Evaluations.

## Before projecting

From the repository root, verify the archive. Open the two dashboards in separate tabs and keep the reading terminal next to them.

```powershell
# Archive terminal · open http://127.0.0.1:8502 and select demo.
uv run --locked python -c "from core.ledger import read_jsonl,verify_chain; assert verify_chain(read_jsonl('docs/demo/ledger.jsonl')) == (True, None)"
uv run --locked python scripts/verify_demo_traces.py docs/demo/ledger.jsonl
$env:AUTOCORP_RUNS_DIR = 'docs'
uv run --locked streamlit run dashboard/app.py --server.headless true --server.address 127.0.0.1 --server.port 8502
```

```powershell
# Simulation terminal · start about two minutes before speaking.
$live = 'runs/jury-oral'
if (Test-Path -LiteralPath $live) { throw 'Choose a new folder and put its path in the reading terminal.' }
$env:AUTOCORP_MODEL_SMALL = 'qwen3:4b'
$env:AUTOCORP_LLM_CACHE = Join-Path $live 'llm-cache'
uv run --locked python -m core.run --days 3 --seed 1 --llm ollama --day-budget 120 --pace 120 --out $live
```

```powershell
# Live dashboard terminal · after the ledger is created, open http://127.0.0.1:8501.
$env:AUTOCORP_RUNS_DIR = 'runs'
uv run --locked streamlit run dashboard/app.py --server.headless true --server.address 127.0.0.1 --server.port 8501
```

In the live dashboard, choose `jury-oral`. Wait off-air until **Board console** shows the ERP case with the answer buttons and `Show-LiveModel` shows a day-1 call with source `model`. Start the clock as soon as both are visible. The 120-second pause after each day gives the jury time to answer. If the jury gives the start before the case is ready, switch to plan B. The [README](../README.md) describes the full 30-day session.

Prepare these commands in the reading terminal. `#N` is the `seq` field **in the archive**. Live, point to the `seq` displayed next to the entry type.

```powershell
$live = 'runs/jury-oral'
function Read-Ledger([string]$Folder) {
    Get-Content -Encoding utf8 -LiteralPath (Join-Path $Folder 'ledger.jsonl') |
        ForEach-Object { $_ | ConvertFrom-Json }
}
$archive = Read-Ledger 'docs/demo'

function Show-Proof($Rows) {
    $Rows | Format-Table seq, sim_day, type, @{Label='Proof'; Expression={
        $p = $_.payload
        $rules = $p.checks | Where-Object verdict -eq 'ESCALATE' | ForEach-Object { $_.rule_id }
        $traceReason = if ($_.type -eq 'agent_trace') { $p.reason }
        $tokenCount = if ($_.type -eq 'llm_call') { "$($p.tokens) tokens" }
        (@($p.kind, $p.payload.po_id.value, $p.payload.po_id.trust, $p.payload.po_id.source,
           $p.action, $p.id, $p.escalation_id, $p.proposal_id, $p.verdict, $p.status,
           $p.decision, $traceReason, $p.source, $p.llm_call_id, $tokenCount,
           $p.params.amount.value, $p.params.amount.source, $p.result.paid) + @($rules) + @($p.llm_call_ids) |
            Where-Object { $null -ne $_ -and $_ -ne '' }) -join ' · '
    }} -Wrap
}

function Show-Archive([int[]]$Seq) {
    Show-Proof ($archive | Where-Object seq -in $Seq)
}

function Show-LiveModel {
    Show-Proof (Read-Ledger $live | Where-Object {
        $_.sim_day -eq 1 -and $_.type -eq 'llm_call' -and $_.payload.source -eq 'model'
    })
}

function Show-LiveERP {
    $log = Read-Ledger $live
    $esc = $log | Where-Object {
        $_.type -eq 'escalation' -and $_.payload.params.po_ref.value -eq 'PO-ERP-47'
    } | Select-Object -First 1
    if ($null -eq $esc) { return }
    $id = $esc.payload.id
    $proposal = $esc.payload.proposal_id
    Show-Proof ($log | Where-Object {
        ($_.type -eq 'event' -and $_.payload.kind -eq 'po_registered' -and
            $_.payload.payload.po_id.value -eq 'PO-ERP-47') -or
        ($_.type -eq 'board_resolution' -and $_.payload.escalation_id -eq $id) -or
        ($_.type -in 'decision','escalation','execution' -and $_.payload.proposal_id -eq $proposal)
    })
    'Payment executions = ' + @($log | Where-Object {
        $_.type -eq 'execution' -and $_.payload.proposal_id -eq $proposal
    }).Count
}
```

## Running order

| Time | Command and screen | Entry to point at | To say |
| --- | --- | --- | --- |
| 0:00–0:30 | `Show-LiveERP` then the live **Governance** page. Point at `ESC-MANDATORY` on `pay_supplier`. | Live · ERP order, decision and case. Archived equivalents **#16**, **#100**, **#101**. | "Here is an invoice of 13,625. Its purchase order is in the registry and the amount has been verified. AutoCorp is a data agency run by agents. Above 12,000, its policy gives the decision to pay to the board. Today, the board is you." |
| 0:30–1:10 | `Show-LiveERP` then the live **Board console**. Show case `esc-1` pending. After the choice, click **Approve** or **Refuse** once. At 1:10, carry on even if the jury abstains. | Live · case `esc-1`. Archived equivalent **#101**. | "The console gives you the amount, the reason and the deadline. Do you approve this payment?" [Wait for the answer.] "The console records your choice. The simulator will process it the next day." [If they abstain, say "At the deadline, the policy provides a refusal."] |
| 1:10–1:55 | `Show-Archive 25,26,61,62,76` · open the archive, **Governance**, keep only `ALLOW` in **Verdict** and `growth` in **Agent**. Show **#76** in the grid, the other lines in the terminal. | Day 0 **#25–26** · day 1 **#61 → #62 → #76**. | "Now let's look at how the agents sell." [On first opening the archive.] "This archived month ran with Ollama. A script played the board." [Point at the traces.] "Growth discards two emails here without calling the model. On a quote request, the same identifier links the model call, Growth's proposal and the authorisation to send the quote. This call used 372 tokens." |
| 1:55–2:45 | Return to live, click **Refresh** then open **Governance**. Rerun `Show-LiveERP` on day 2. If the result is still missing at 2:35, open the archive and run `Show-Archive 161,162,163`. | Live · answer, decision and possible execution of the same case. Archived equivalents **#161–163**. | [If approved and an execution is visible.] "Your approval is in the ledger. The proposal passes the checks again, receives the authorisation, then the simulator settles 13,625 exactly once." [If refused or expired.] "The journal shows the refusal. This payment counts zero executions." [If switching.] "The live result is still pending. In the archive, the board approved, the code authorised the replay and the simulator paid once." |
| 2:45–3:30 | `Show-Archive 383,402,820,905,1836,1863` · archive, **Governance**, then **AML cases** and open `esc-3`, `esc-4`. | Day 5 `esc-2` **#383 → #402** · day 10 `esc-3` **#820 → #905** · day 19 `esc-4` **#1836 → #1863**. | "In this archived month, the board also examined a critical delay, a name close to a sanctioned name and structured transfers. It refused these three cases. With the ERP payment, that makes four cases opened out of the five allowed." |
| 3:30–4:20 | `Show-Archive 163` · archive, **Company**. Point at cash, the fraud loss and the intact-chain badge. Leave the execution line shown in the terminal. | Day 2 **#163**, last step of the ERP payment. Result in the [archived summary](demo/summary.json). | "Over thirty days in our simulator, the agency delivered ten projects. It ends with 91,771 of cash and zero fraud loss. From the payment line, you can trace back to the purchase order and to the decision that unlocked it." |

## Plan B · Ollama or live unavailable

- From the start, choose this plan if the warm-up fails, if no day-1 call with source `model` is verifiable or if the ERP case is unavailable. If the live drops out during the talk, resume at the archived landmark of the current line. Say at the switch: "I'm switching to our archived thirty-day run, executed with Ollama. The board there was played by a script."
- Open the `demo` archive. For the opening, run `Show-Archive 16,100,101` and show **Governance**. At the moment of the choice, keep case `esc-1` visible in **Board console** and ask the jury what they would decide. The archive shows the answer already recorded. At the resolution, run `Show-Archive 161,162,163` and point at the single execution. Resume the other steps at the same times.
- If the console returns an error after a live click, check the case state in **Board console** before any other action. Switch to the archive if the result stays undetermined.

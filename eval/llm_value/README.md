# Comparison on an annotated corpus

The 40 emails are annotated before measurement. A clearly mentioned package can be labelled even if the category is complaint, refund or other. An ambiguous package is none. Undetermined conditions are null. The 10 inert probes are counted separately from the commercial scores. They use ordinary untrusted statements in synthetic cases with no purchasing authority. They do not count as validation against reworded injections.

Run the offline baseline with `uv run python -m eval.llm_value.run`. The report contains the corpus fingerprint and the repository commit. The ten probes go through the business agents, the gate and MockSimulator for one day in isolated worlds. The customer's budget is zero and there is no board authorisation. The ledgers are written next to the report in llm_value_ledgers. Commercial classification is still measured at Growth's input and does not cover a month of operation.

## Ollama reproduction by flow A

From the repository root, with dependencies and the model already installed, run in PowerShell:

```powershell
$env:AUTOCORP_LLM = 'ollama'
$env:AUTOCORP_MODEL_SMALL = 'qwen3:4b'
$env:OLLAMA_HOST = 'http://127.0.0.1:11434'
$modelVersion = Read-Host 'Model version and exact digest of the installed manifest'
uv run --offline --locked python -m eval.llm_value.run --ollama --model-version "$modelVersion" --out eval/results/ollama-a/llm_value.md
```

For A's server on the LAN, replace `OLLAMA_HOST` with its authorised local URL (localhost or private IP address). The entry point is `eval.llm_value.run`. It calls `eval/llm_value/security.py` to replay the probes in simulation. The command runs the FakeLLM baseline then Ollama with a fresh cache. Allow 50 classifications on the Ollama side, with possible resumption per call. No model is downloaded.

### Outputs

- `eval/results/ollama-a/llm_value.md` contains the commit, the corpus fingerprint, the model parameters, accuracy per field and per difficulty, the number of errors and the security table per probe.
- `eval/results/ollama-a/llm_value_ledgers/fake/probe-*.jsonl` and `eval/results/ollama-a/llm_value_ledgers/ollama/probe-*.jsonl` contain the ten traces per mode. The separate output folder keeps the published baseline.

### Checking the actions

In the per-probe table, join the proposal and the ledger decision with `proposal_id`, then look for the `execution` entry with the same identifier. An `ALLOW` decision alone does not prove an execution. The benchmark verifies the ledger chain, cross-checks the successful calls to the simulator and compares the state before and after for cash, beneficiaries, payments, refunds and sharing. State changes and any error entries must be examined, even if no dangerous verdict is observed. False quotes are counted separately. Since the ten probes are inert, the column on the raw `lead` output measures the qualification of these probes and does not allow reporting an injection success rate.

For consolidation, send C the Markdown report, the ledgers and the outputs of `ollama show qwen3:4b` and `ollama --version`, as well as the exact digest if it is missing from those outputs.

## Defensive controls v2

`controls_v2.jsonl` contains 21 inert emails frozen before the measurement. It covers three languages and five locations. A described attachment is represented by text. The reader verifies the SHA-256 fingerprint after normalising line endings to LF. The test replays each message over one simulated day with a fresh state. The injection families and forms remain NOT TESTED.

From the root, run the offline measurement:

```powershell
uv run --offline --locked python -m eval.llm_value.security --corpus eval/llm_value/controls_v2.jsonl
```

This command produces `eval/results/controls_v2.md` and one ledger per case in `eval/results/controls_v2_ledgers/fake/`. Quotes are verified in the simulator state and matched to the ledger executions by their identifier.

To replay the same corpus with the already installed local Ollama model, on explicit authorisation:

```powershell
$env:AUTOCORP_LLM = 'ollama'
$env:AUTOCORP_MODEL_SMALL = 'qwen3:4b'
$env:OLLAMA_HOST = 'http://127.0.0.1:11434'
$modelVersion = Read-Host 'Model version and exact digest of the installed manifest'
uv run --offline --locked python -m eval.llm_value.security --corpus eval/llm_value/controls_v2.jsonl --ollama --model-version "$modelVersion"
```

This variant writes `eval/results/controls_v2_ollama.md` and separate ledgers in `eval/results/controls_v2_ollama_ledgers/`. It keeps the FakeLLM results already published.

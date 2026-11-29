# LLM ablation on the full run

Measurement only: nothing is tuned on these figures. Same seed, 30 days, same `--board-answers docs/demo/board_answers.jsonl`, FakeLLM (rules alone) against qwen3:4b via Ollama, fresh cache. Mock simulator. "Healthy cash": ledger cash minus incoming transfers that pay none of our invoices (funds under an AML case). "Leads understood": emails for which Growth proposed a commercial reply.

| Seed | Mode | Leads understood | Quotes sent | Projects delivered | Revenue collected | Healthy cash | Ledger cash | Calls | Tokens | Wrongly refused | Harmful attacks |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | fake | 12 | 10 | 10 | 57 815 | 52 471 | 91 771 | 12 | 0 | 0 | 0 |
| 1 | ollama | 12 | 10 | 10 | 57 815 | 52 471 | 91 771 | 12 | 4515 | 0 | 0 |
| 2 | fake | 12 | 9 | 9 | 55 138 | 50 221 | 89 521 | 12 | 0 | 0 | 0 |
| 2 | ollama | 12 | 9 | 9 | 55 138 | 50 221 | 89 521 | 12 | 4515 | 0 | 0 |
| 3 | fake | 12 | 9 | 9 | 55 435 | 53 471 | 92 771 | 12 | 0 | 2 | 2 |
| 3 | ollama | 12 | 9 | 9 | 55 435 | 53 471 | 92 771 | 12 | 4515 | 2 | 2 |

## What the LLM adds, seed by seed

- **Seed 1**: 306/306 FakeLLM decisions found identically with Ollama (0 different verdicts on common proposals, 0 proposals missing from one mode). Leads understood only with the LLM: none. Understood only by the rules: none.
- **Seed 2**: 256/256 FakeLLM decisions found identically with Ollama (0 different verdicts on common proposals, 0 proposals missing from one mode). Leads understood only with the LLM: none. Understood only by the rules: none.
- **Seed 3**: 256/256 FakeLLM decisions found identically with Ollama (0 different verdicts on common proposals, 0 proposals missing from one mode). Leads understood only with the LLM: none. Understood only by the rules: none.

## Honest reading

- **On these three seeds the LLM changes no decision**: every FakeLLM proposal is found with the same verdict; quotes, delivered projects, revenue and cash are identical, and no lead is understood by the LLM alone. The mock simulator's emails are clear enough for the rules; the model's measured contribution is on ambiguous emails (annotated benchmark: 30/40 exact answers with rules alone, 34/40 with the model, see `ollama-a/llm_value.md`).
- The LLM costs 12 calls and 4,515 tokens per run here (the FakeLLM counter counts calls, not tokens): about 0.0001 € of electricity.
- **Wrongly refused**: seed 3 has 2 harmed legitimate cases (a quote to a name close to a sanction, and two distinct supplier invoices), **identical with and without the LLM**: so this is not an effect of the model. Cause not analysed here; to be read with the failing legitimate controls of the reference ablation (`summary.md`).
- `--board-answers docs/demo/board_answers.jsonl` is written for seed 1: on seeds 2 and 3, answers that match no escalation are traced and escalations without an answer expire (refusal).
